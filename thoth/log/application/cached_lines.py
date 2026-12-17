"""Incremental tail reader for newline-delimited JSON files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from osiris.platform import FileSystem, RealFileSystem


def parse_json_lines(raw: str) -> list[dict[str, Any]]:
    """Parse newline-delimited JSON objects, ignoring corrupt/zero-byte lines."""
    entries: list[dict[str, Any]] = []
    for line in raw.splitlines():
        try:
            entry = json.loads(line.strip("\0"))
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


class CachedLines:
    """Reads a JSONL file incrementally so repeated queries avoid re-parsing."""

    def __init__(self, files: FileSystem, path: Path) -> None:
        self._files = files
        self._path = path
        self._is_real = isinstance(files, RealFileSystem)
        self._identity: tuple[int, int] | None = None
        self._offset = 0
        self._mtime_ns = -1
        self._last_raw = ""
        self._entries: list[dict[str, Any]] = []
        self._version = 0
        self._reset_epoch = 0

    def reset(self) -> None:
        self._identity = None
        self._offset = 0
        self._mtime_ns = -1
        self._last_raw = ""
        self._entries = []
        self._version += 1
        self._reset_epoch += 1

    def read(self) -> tuple[list[dict[str, Any]], int, int]:
        if self._is_real:
            self._sync_real()
        else:
            self._sync_virtual()
        return self._entries, self._version, self._reset_epoch

    def _sync_real(self) -> None:
        try:
            st = self._path.stat()
        except FileNotFoundError:
            if self._entries or self._offset:
                self.reset()
            return
        identity = (st.st_dev, st.st_ino)
        if (
            identity == self._identity
            and st.st_size == self._offset
            and st.st_mtime_ns == self._mtime_ns
        ):
            return
        if identity == self._identity and st.st_size > self._offset:
            self._read_tail(st.st_mtime_ns)
            return
        self._identity = identity
        self._offset = 0
        self._entries = []
        self._reset_epoch += 1
        self._read_tail(st.st_mtime_ns)

    def _read_tail(self, mtime_ns: int) -> None:
        with self._path.open("rb") as handle:
            handle.seek(self._offset)
            chunk = handle.read()
        if not chunk:
            self._mtime_ns = mtime_ns
            return
        cut = chunk.rfind(b"\n")
        if cut < 0:
            self._mtime_ns = mtime_ns
            return
        raw_complete = chunk[: cut + 1]
        text = raw_complete.decode("utf-8", errors="replace")
        self._entries.extend(parse_json_lines(text))
        self._offset += len(raw_complete)
        self._mtime_ns = mtime_ns
        self._version += 1

    def _sync_virtual(self) -> None:
        if not self._files.exists(self._path):
            if self._entries or self._last_raw:
                self.reset()
            return
        raw = self._files.read(self._path)
        if raw == self._last_raw:
            return
        if self._last_raw and raw.startswith(self._last_raw):
            self._entries.extend(parse_json_lines(raw[len(self._last_raw) :]))
        else:
            self._entries = parse_json_lines(raw)
            self._reset_epoch += 1
        self._last_raw = raw
        self._version += 1

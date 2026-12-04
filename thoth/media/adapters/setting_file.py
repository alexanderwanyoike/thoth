"""A setting kept as one line of text in a file of its own."""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FileSystem


def setting_text(files: FileSystem, path: Path) -> str | None:
    """The file's text, stripped; None if there is no file. A file that
    cannot be read raises, as each setting decides what that means."""
    if not files.exists(path):
        return None
    return files.read(path).strip()

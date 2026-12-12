"""Folders collapsed on this Screen. Home identifies loose Conversations."""

import json
from contextlib import suppress
from pathlib import Path

from osiris.platform import FileSystem


class SidebarFolds:
    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._path = home / ".local/state/osiris/harness/sidebar-folds.json"
        self.folders = self._read()

    def _read(self) -> set[Path]:
        try:
            saved = json.loads(self._files.read(self._path))
        except OSError, ValueError:
            return set()
        if not isinstance(saved, list):
            return set()
        return {Path(item) for item in saved if isinstance(item, str)}

    def toggle(self, folder: Path) -> None:
        self.folders.symmetric_difference_update({folder})
        with suppress(OSError):
            self._files.write(self._path, json.dumps(sorted(map(str, self.folders))))

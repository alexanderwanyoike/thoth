"""Generated pictures, kept as the person's own files."""

from dataclasses import dataclass
from pathlib import Path

from osiris.platform import FileSystem

PICTURES = "Pictures/Osiris"


@dataclass(frozen=True)
class PictureFolder:
    _files: FileSystem
    _home: Path

    def keep(self, name: str, data: bytes) -> Path:
        folder = self._home / PICTURES
        path = folder / f"{name}.png"
        number = 2
        while self._files.exists(path):
            path = folder / f"{name}-{number}.png"
            number += 1
        self._files.write_bytes(path, data)
        return path

"""Generated pictures, kept as the person's own files."""

from dataclasses import dataclass
from pathlib import Path

from osiris.platform import FileSystem

PICTURES = "Pictures/Osiris"


def keep_picture(files: FileSystem, home: Path, name: str, data: bytes) -> Path:
    folder = home / PICTURES
    path = folder / f"{name}.png"
    number = 2
    while files.exists(path):
        path = folder / f"{name}-{number}.png"
        number += 1
    files.write_bytes(path, data)
    return path


@dataclass(frozen=True)
class PictureFolder:
    """The person's Pictures folder, where a generated picture is theirs."""

    _files: FileSystem
    _home: Path

    def keep(self, name: str, data: bytes) -> Path:
        return keep_picture(self._files, self._home, name, data)

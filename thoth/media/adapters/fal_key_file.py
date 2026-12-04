from dataclasses import dataclass
from pathlib import Path

from osiris.platform import FileSystem

from thoth.media.adapters.key import fal_key, remove_fal_key, save_fal_key


@dataclass(frozen=True)
class FileFalKey:
    _files: FileSystem
    _home: Path

    def read(self) -> str | None:
        return fal_key(self._files, self._home)

    def save(self, key: str) -> None:
        save_fal_key(self._files, self._home, key)

    def remove(self) -> None:
        remove_fal_key(self._files, self._home)

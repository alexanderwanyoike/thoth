"""The Image model a person has made their default, as plain text."""

from dataclasses import dataclass
from pathlib import Path

from osiris.platform import FileSystem

from thoth.media.adapters.setting_file import setting_text

MODEL_FILE = ".config/osiris/media/image-model"


@dataclass(frozen=True)
class FileModelChoice:
    _files: FileSystem
    _home: Path

    def read(self) -> str | None:
        """None when the file is not there, or cannot be read."""
        try:
            return setting_text(self._files, self._home / MODEL_FILE) or None
        except OSError, ValueError:
            return None

    def save(self, model: str) -> None:
        self._files.write(self._home / MODEL_FILE, f"{model}\n")

    def clear(self) -> None:
        self._files.remove(self._home / MODEL_FILE)

from pathlib import Path

from osiris.platform import FileSystem

from thoth.trust import auto_mode_on


class AutoModeFile:
    """The person's Auto mode setting, kept as a file in their home."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._home = home

    def auto_mode(self) -> bool:
        return auto_mode_on(self._files, self._home)

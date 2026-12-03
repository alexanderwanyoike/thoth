"""Kept as a file in the person's home, so the Harness and its own tool
server, separate processes, read the same choice."""

from pathlib import Path

from osiris.platform import FileSystem

#: Named for what Auto mode replaced, so a person who had it on stays in it.
AUTO_MODE = ".config/osiris/harness/allow-everything"


class AutoModeFile:
    """The person's Auto mode setting."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._path = home / AUTO_MODE

    def auto_mode(self) -> bool:
        return self._files.exists(self._path)

    def turn(self, *, on: bool) -> None:
        if on:
            self._files.write(self._path, "")
        else:
            self._files.remove(self._path)

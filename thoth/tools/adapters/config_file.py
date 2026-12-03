from collections.abc import Callable
from pathlib import Path
from typing import Any

from osiris.platform import FileSystem

from thoth.engine_config import ENGINE_CONFIG, edit, read


class EngineConfigFile:
    """The Engine's config in the person's home."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._path = home / ENGINE_CONFIG

    def read(self) -> dict[str, Any]:
        return read(self._files, self._path)

    def edit(self, change: Callable[[dict[str, Any]], bool]) -> bool:
        return edit(self._files, self._path, change)

"""FAL as the tool server reaches it, with the key read at each request so a
key saved or removed in Settings counts without restarting anything."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from osiris.platform import FileSystem

from thoth.media.adapters.key import fal_key
from thoth.media.domain import NotSpent
from thoth.media.ports.image_maker import ImageMaker


class ConnectedFal:
    def __init__(
        self, files: FileSystem, home: Path, maker_for: Callable[[str], ImageMaker]
    ) -> None:
        self._files = files
        self._home = home
        self._maker_for = maker_for

    def make(self, description: str, model: str) -> bytes:
        key = fal_key(self._files, self._home)
        if key is None:
            raise NotSpent(
                "FAL is not connected. The person can add a key in Settings, "
                "in the Media section of Models."
            )
        return self._maker_for(key).make(description, model)

from pathlib import Path
from typing import Protocol


class PictureShelf(Protocol):
    def keep(self, name: str, data: bytes) -> Path:
        """Keep a picture under ``name``, never over an older one. Return its
        path."""
        ...

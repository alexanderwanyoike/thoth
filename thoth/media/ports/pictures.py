"""Where pictures and the person's choice of Image model are kept."""

from pathlib import Path
from typing import Protocol


class ModelChoice(Protocol):
    """The Image model the person made their default; None until they do."""

    def read(self) -> str | None: ...

    def save(self, model: str) -> None: ...

    def clear(self) -> None: ...


class PictureShelf(Protocol):
    def keep(self, name: str, data: bytes) -> Path:
        """Keep a picture under ``name``, never over an older one; where."""
        ...

from pathlib import Path
from typing import Protocol


class Launches(Protocol):
    def launch(self, argv: list[str], folder: Path) -> None: ...

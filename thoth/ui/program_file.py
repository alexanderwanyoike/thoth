"""A Program's file, as the Code page shows it."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProgramFile:
    """The file ``relative`` in the folder of the Program ``label``."""

    folder: Path
    label: str
    relative: Path

    @property
    def path(self) -> Path:
        return self.folder / self.relative

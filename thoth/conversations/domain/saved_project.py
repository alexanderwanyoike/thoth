from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SavedProject:
    """A Project the person created, with the ISO time it was made."""

    name: str
    folder: Path
    made: str

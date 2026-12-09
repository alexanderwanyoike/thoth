from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WorkspaceLocation:
    folder: Path
    project: str

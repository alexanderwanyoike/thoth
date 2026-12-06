from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PreparedProgram:
    argv: tuple[str, ...]
    folder: Path
    launch_id: str

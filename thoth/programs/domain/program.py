"""A Program in ~/Code, as Thoth shows it."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from thoth.programs.domain.installed import Installed


@dataclass(frozen=True)
class Program:
    name: str
    label: str
    description: str
    #: The drawing it was made with, if it has one.
    icon_file: Path | None
    #: The icon theme's name to draw it by when it has no drawing.
    icon_name: str
    #: The command that runs it, from its folder.
    run: tuple[str, ...]
    #: Its folder, which holds its source.
    source: Path
    installed: Installed

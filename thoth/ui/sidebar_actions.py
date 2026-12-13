"""What the sidebar's lines and buttons do, which the window decides."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SidebarActions:
    open_past: Callable[[str], None]
    new: Callable[[], None]
    new_project: Callable[[], None]
    new_in: Callable[[Path], None]
    remove_project: Callable[[Path], None]
    archive: Callable[[str], None]
    delete: Callable[[str, str], None]
    fold: Callable[[Path | None], None]

"""What the Canvas opens besides a Program's files."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gtk


@dataclass(frozen=True)
class CanvasTools:
    """A terminal in a folder, the first Program's or else ``home``, and a
    web page that tells its title; the Canvas offers neither without it."""

    terminal: Callable[[Path], Gtk.Widget] | None = None
    page: Callable[[str, Callable[[str], None]], Gtk.Widget] | None = None
    home: Path | None = None

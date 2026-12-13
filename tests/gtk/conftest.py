"""GTK tests run headless under Xvfb, and skip where there is no GTK 4.

To run them by hand, see README.md.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

pytest.importorskip("gi")
try:
    # Why: imported to set every GTK library's version before any of them loads.
    import thoth.ui  # noqa: F401
except ValueError, ImportError:
    pytest.skip("GTK 4 is not available", allow_module_level=True)
from gi.repository import GLib, Gtk

if not Gtk.init_check():
    pytest.skip("no display to draw on", allow_module_level=True)

from thoth.programs import Installed, Program
from thoth.ui.look_parts import LookParts

#: The smallest PNG there is: one transparent pixel.
PNG_1X1 = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360f8cfc0f01f0005000201a3"
    "5ac3e30000000049454e44ae426082"
)


def look_parts() -> LookParts:
    """What the composition root gives the window's look, from Osiris."""
    from thoth.bootstrap.main import osiris_look_parts

    return osiris_look_parts()


def a_program(
    name: str = "pomodoro",
    label: str = "Pomodoro",
    source: Path | None = None,
    installed: Installed = Installed.NOT_INSTALLED,
    description: str = "x",
) -> Program:
    """A Program in ~/Code, as the window is given it."""
    return Program(
        name=name,
        label=label,
        description=description,
        icon_file=None,
        icon_name="application-x-executable",
        run=("python3", "main.py"),
        source=source or Path("/home/tester/Code") / name,
        installed=installed,
    )


def settle(until: Callable[[], bool], seconds: float = 3.0) -> bool:
    deadline = time.monotonic() + seconds
    context = GLib.MainContext.default()
    while time.monotonic() < deadline:
        while context.pending():
            context.iteration(False)
        if until():
            return True
        time.sleep(0.02)
    return False


def widgets(root: Gtk.Widget) -> Iterator[Gtk.Widget]:
    """Every widget under root, depth first."""
    yield root
    child = root.get_first_child()
    while child is not None:
        yield from widgets(child)
        child = child.get_next_sibling()


def texts(root: Gtk.Widget) -> list[str]:
    return [w.get_text() for w in widgets(root) if isinstance(w, Gtk.Label)]


def now(work: Callable[[], object], done: Callable[[object], None]) -> None:
    """Background work run on the spot, so tests need no main loop."""
    done(work())


def find(root: Gtk.Widget, kind: type, text: str | None = None) -> Gtk.Widget:
    """The first widget of a kind whose label or placeholder is text, if given.

    Matching the placeholder matters for entries: composite widgets carry
    entries of their own (a DropDown has a search entry inside its popover).
    """
    for widget in widgets(root):
        if not isinstance(widget, kind):
            continue
        names = (
            getattr(widget, "get_label", lambda: None)(),
            getattr(widget, "get_placeholder_text", lambda: None)(),
        )
        if text is None or text in names:
            return widget
    raise LookupError(f"no {kind.__name__} {text or ''} under {root}")


def shown(root: Gtk.Widget) -> list[str]:
    """Label texts a person can see: hidden widgets and everything in them skipped."""
    if not root.get_visible():
        return []
    found = [root.get_text()] if isinstance(root, Gtk.Label) else []
    child = root.get_first_child()
    while child is not None:
        found += shown(child)
        child = child.get_next_sibling()
    return found

"""Where Thoth's drawer is: summoned, closed or filling the screen.

The harness-drawer@osiris Cinnamon extension places and slides it, as GTK4
on X11 gives an application no way to place its own window. Without the
extension the window does what it can.
"""

from collections.abc import Callable
from typing import Protocol


class DrawerWindow(Protocol):
    def summon(self) -> None: ...

    def hidden(self) -> None:
        """Put away what floats beside the drawer."""
        ...

    def minimize(self) -> None: ...

    def maximize(self) -> None: ...

    def unmaximize(self) -> None: ...


class Extension(Protocol):
    """The Cinnamon extension; ``failed`` runs when it does not answer."""

    def close(self, failed: Callable[[], None]) -> None: ...

    def expand(self, expanded: bool, failed: Callable[[], None]) -> None: ...


class Placement:
    """``window`` gives the drawer, or nothing until GTK has built it."""

    def __init__(
        self,
        window: Callable[[], DrawerWindow | None],
        extension: Extension,
        visibility: Callable[[bool], None] | None = None,
    ) -> None:
        self._window = window
        self._extension = extension
        self._open = False
        self._visibility = visibility

    @property
    def open(self) -> bool:
        return self._open

    @open.setter
    def open(self, visible: bool) -> None:
        self._open = visible
        if self._visibility is not None:
            self._visibility(visible)

    def summon(self) -> None:
        window = self._window()
        if window is None:
            return
        self.open = True
        window.summon()

    def close(self) -> None:
        """Slide the drawer away; minimise it if the extension cannot."""
        window = self._window()
        if window is None:
            return
        self.open = False
        window.hidden()
        self._extension.close(failed=window.minimize)

    def expand(self, expanded: bool) -> None:
        """Fill the screen above the dock, or restore the drawer; maximise
        instead if the extension cannot."""
        window = self._window()
        if window is None:
            return
        fallback = window.maximize if expanded else window.unmaximize
        self._extension.expand(expanded, failed=fallback)

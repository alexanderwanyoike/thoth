"""Running work off the main loop, as the window's jobs are given it."""

from collections.abc import Callable
from typing import Protocol


class Background(Protocol):
    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        """Run ``work`` off the main loop and hand its result to ``done`` on it."""
        ...

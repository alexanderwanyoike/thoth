"""Running work off the main loop, as the window's jobs are given it."""

import threading
from collections.abc import Callable
from typing import Protocol

from gi.repository import GLib


class Background(Protocol):
    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        """Run ``work`` off the main loop and hand its result to ``done`` on it."""
        ...


#: Call back after some seconds, on the main loop.
type Later = Callable[[int, Callable[[], None]], None]


def off_main_loop[T](
    work: Callable[[], T],
    done: Callable[[T], None],
    failed: Callable[[Exception], None],
) -> None:
    """Run ``work`` on a thread and hand its result to ``done`` on the main
    loop; an error goes to ``failed`` on the thread."""

    def run() -> None:
        try:
            result = work()
        except Exception as error:  # Any error is the caller's to show.
            failed(error)
            return

        def finish() -> bool:
            done(result)
            # GLib.SOURCE_REMOVE, which GI leaves untyped: it runs once.
            return False

        GLib.idle_add(finish)

    threading.Thread(target=run, daemon=True).start()

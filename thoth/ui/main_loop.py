"""The GLib adapter for the report ports. It is the only code that passes the
use cases' reports to GTK's main loop."""

from collections.abc import Callable
from threading import current_thread, main_thread

from gi.repository import GLib


class MainLoopReports[Reported]:
    """Passes each change to every subscriber, in the order they subscribed,
    on the main loop."""

    def __init__(self) -> None:
        self._subscribers: list[Callable[[Reported], None]] = []

    def subscribe(self, *subscribers: Callable[[Reported], None]) -> None:
        self._subscribers.extend(subscribers)

    def report(self, change: Reported) -> None:
        GLib.idle_add(self._on_main_loop, change)

    def deliver(self, change: Reported) -> None:
        """Pass the change on now, from the main loop."""
        for subscriber in self._subscribers:
            subscriber(change)

    def _on_main_loop(self, change: Reported) -> bool:
        self.deliver(change)
        return False


def on_main_loop(work: Callable[[], None]) -> None:
    if current_thread() is main_thread():
        work()
    else:
        GLib.idle_add(work)

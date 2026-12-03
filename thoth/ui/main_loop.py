"""The GLib adapter for the report ports. It is the only code that passes the
use cases' reports to GTK's main loop."""

from collections.abc import Callable

from gi.repository import GLib


class MainLoopReports[Change]:
    """Passes each change to every subscriber, in the order they subscribed,
    on the main loop."""

    def __init__(self) -> None:
        self._subscribers: list[Callable[[Change], None]] = []

    def subscribe(self, *subscribers: Callable[[Change], None]) -> None:
        self._subscribers.extend(subscribers)

    def report(self, change: Change) -> None:
        GLib.idle_add(self._on_main_loop, change)

    def deliver(self, change: Change) -> None:
        """Pass the change on now, from the main loop."""
        for subscriber in self._subscribers:
            subscriber(change)

    def _on_main_loop(self, change: Change) -> bool:
        self.deliver(change)
        return False

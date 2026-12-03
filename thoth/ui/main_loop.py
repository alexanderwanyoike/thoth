"""The GLib adapter for the report port. It is the only code that passes the
Engine's events to GTK's main loop."""

from collections.abc import Callable

from gi.repository import GLib

from thoth.conversations import Change

Subscriber = Callable[[Change], None]


class MainLoopReports:
    """Passes each change to every subscriber, in the order they subscribed,
    on the main loop."""

    def __init__(self) -> None:
        self._subscribers: list[Subscriber] = []

    def subscribe(self, *subscribers: Subscriber) -> None:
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

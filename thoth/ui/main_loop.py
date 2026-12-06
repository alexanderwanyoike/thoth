"""The GLib adapter for the report ports. It is the only code that passes the
use cases' reports to GTK's main loop."""

from collections import deque
from collections.abc import Callable
from concurrent.futures import Future
from threading import current_thread, main_thread

from gi.repository import GLib


class MainLoopReports[Reported]:
    """Passes each change to every subscriber, in the order they subscribed,
    on the main loop."""

    def __init__(self) -> None:
        self._subscribers: list[Callable[[Reported], None]] = []
        self._pending: deque[Reported] = deque()
        self._delivering = False

    def subscribe(self, *subscribers: Callable[[Reported], None]) -> None:
        self._subscribers.extend(subscribers)

    def report(self, change: Reported) -> None:
        GLib.idle_add(self._on_main_loop, change)

    def deliver(self, change: Reported) -> None:
        """Pass the change on now, from the main loop."""
        self._pending.append(change)
        if self._delivering:
            return
        self._delivering = True
        try:
            while self._pending:
                event = self._pending.popleft()
                for subscriber in self._subscribers:
                    subscriber(event)
        finally:
            self._delivering = False

    def _on_main_loop(self, change: Reported) -> bool:
        self.deliver(change)
        return False


def on_main_loop(work: Callable[[], None]) -> None:
    if current_thread() is main_thread():
        work()
    else:
        GLib.idle_add(work)


def call_on_main_loop[T](work: Callable[[], T]) -> T:
    if current_thread() is main_thread():
        return work()
    result: Future[T] = Future()

    def complete() -> bool:
        try:
            result.set_result(work())
        except Exception as error:
            result.set_exception(error)
        return False

    GLib.idle_add(complete)
    return result.result()

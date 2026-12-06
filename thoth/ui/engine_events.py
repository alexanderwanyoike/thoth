"""What the window does as the Engine connects, speaks and fails: it takes
the Engine's ports on each connect, hears each event, and shows why the
Engine cannot be reached. The connection calls it on its own thread, so
anything drawn is handed to the main loop."""

from collections.abc import Callable
from typing import Protocol

from gi.repository import GLib

from thoth.conversations import Contexts
from thoth.engine import Event
from thoth.ui.engine_link import Connection, Hears


class EventsHost(Protocol):
    """What the Engine's connection changes and calls on the application."""

    contexts: Contexts
    hearing: Hears
    #: Whether the Engine has connected once; until then the footer says
    #: what holds it up.
    engine_reached: bool
    #: The Engine's process, which the agent's commands descend from.
    engine_pid: int | None
    problem: str

    def refresh(self) -> bool: ...

    def refresh_offers(self) -> None: ...

    def start_waiting(self) -> bool: ...

    def load_history(self) -> None: ...


class EngineEvents:
    """The listener the Engine's connection tells, for as long as Thoth runs."""

    def __init__(self, host: EventsHost) -> None:
        self._host = host

    def engine_connected(self, connected: Connection) -> None:
        host = self._host
        host.engine_reached = True
        host.engine_pid = connected.pid
        self.use(connected)
        GLib.idle_add(host.refresh)
        GLib.idle_add(_once, host.refresh_offers)
        GLib.idle_add(host.start_waiting)
        GLib.idle_add(_once, host.load_history)

    def use(self, connection: Connection) -> None:
        self._host.contexts = connection.engine

    def engine_event(self, event: Event) -> None:
        self._host.hearing.heard(event)

    def engine_unreachable(self, message: str) -> None:
        self._host.problem = message
        GLib.idle_add(self._host.refresh)


def _once(job: Callable[[], None]) -> bool:
    job()
    return GLib.SOURCE_REMOVE

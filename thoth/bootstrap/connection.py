"""The Engine connection: it finds the Engine, passes on its events, and
connects again when the Engine goes away."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from thoth.accounts import Accounts
from thoth.conversations import LoggedEngine, Logs
from thoth.engine import Engine

if TYPE_CHECKING:
    # Only for the type checker: importing the window's package loads GTK.
    from thoth.bootstrap.engine_link import ConnectedEngine, EngineListener


@dataclass(frozen=True)
class Connected:
    """What one connection to the Engine gives."""

    #: Any Engine with the ports the window uses, so each Engine's connector
    #: can give one.
    engine: ConnectedEngine
    accounts: Accounts
    #: The Engine's process, which the agent's commands descend from.
    pid: int | None
    #: A new service, not the one the last connect found: what the old one
    #: ran and held is gone with it.
    restarted: bool = True


class Reconnects(Protocol):
    """The Harness, as each connect gives it the Engine."""

    def reconnect(self, engine: Engine, *, restarted: bool) -> None: ...


class EngineConnection:
    def __init__(
        self,
        connect: Callable[[], Connected],
        wait: Callable[[], None],
        *,
        harness: Reconnects,
        log: Logs,
        on_connected: Callable[[Connected], None] = lambda _: None,
    ) -> None:
        self._connect = connect
        self._wait = wait
        self._harness = harness
        self._log = log
        self._on_connected = on_connected
        #: The sessions Thoth works in, which outlive a connect.
        self._ours: set[str] = set()

    def run_once(self, listener: EngineListener) -> None:
        """Connect, pass on every event until the stream ends, then wait.

        The service can restart underneath us; the stream then ends or
        errors, and the next run finds the Engine again.
        """
        try:
            connected = self._connect()
            engine = LoggedEngine(connected.engine, self._log, self._ours)

            def ready() -> None:
                self._harness.reconnect(engine, restarted=connected.restarted)
                self._on_connected(connected)
                listener.engine_connected(connected)

            for event in engine.events(ready):
                listener.engine_event(event)
            listener.engine_unreachable(
                "The Engine is not reachable: event stream ended"
            )
        except Exception as error:  # Any error is shown, then retried.
            listener.engine_unreachable(f"The Engine is not reachable: {error}")
        self._wait()

    def run(self, listener: EngineListener) -> None:
        """For as long as Thoth runs."""
        while True:
            self.run_once(listener)

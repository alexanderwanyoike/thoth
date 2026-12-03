"""The Engine connection: it finds the Engine, passes on its events, and
connects again when the Engine goes away."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from thoth.accounts import Accounts
from thoth.opencode import OpencodeEngine

if TYPE_CHECKING:
    # Only for the type checker: importing the window's package loads GTK.
    from thoth.ui.engine_link import EngineListener


@dataclass(frozen=True)
class Connected:
    """What one connection to the Engine gives."""

    engine: OpencodeEngine
    accounts: Accounts
    #: The Engine's process, which the agent's commands descend from.
    pid: int | None
    #: A new service, not the one the last connect found: what the old one
    #: ran and held is gone with it.
    restarted: bool = True


class EngineConnection:
    def __init__(
        self, connect: Callable[[], Connected], wait: Callable[[], None]
    ) -> None:
        self._connect = connect
        self._wait = wait

    def run_once(self, listener: EngineListener) -> None:
        """Connect, pass on every event until the stream ends, then wait.

        The service can restart underneath us; the stream then ends or
        errors, and the next run finds the Engine again.
        """
        try:
            connected = self._connect()
            listener.engine_connected(connected)
            for event in connected.engine.events():
                listener.engine_event(event)
        except Exception as error:  # Any error is shown, then retried.
            listener.engine_unreachable(f"The Engine is not reachable: {error}")
        self._wait()

    def run(self, listener: EngineListener) -> None:
        """For as long as Thoth runs."""
        while True:
            self.run_once(listener)

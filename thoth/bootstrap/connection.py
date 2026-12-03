"""The Engine connection: it finds the Engine, passes on its events, and
connects again when the Engine goes away."""

from collections.abc import Callable
from dataclasses import dataclass

from thoth.accounts import Accounts
from thoth.engine import Event
from thoth.opencode import OpencodeEngine


@dataclass(frozen=True)
class Connected:
    """What one connection to the Engine gives."""

    # The window uses the adapter's Skills, servers and context too, until
    # those have ports of their own.
    engine: OpencodeEngine
    accounts: Accounts
    #: The Engine's process, which the agent's commands descend from.
    pid: int | None


class EngineConnection:
    def __init__(
        self, connect: Callable[[], Connected], wait: Callable[[], None]
    ) -> None:
        self._connect = connect
        self._wait = wait

    def run_once(
        self,
        on_connected: Callable[[Connected], None],
        on_event: Callable[[Event], None],
        on_problem: Callable[[str], None],
    ) -> None:
        """Connect, pass on every event until the stream ends, then wait.

        The service can restart underneath us; the stream then ends or
        errors, and the next run finds the Engine again.
        """
        try:
            connected = self._connect()
            on_connected(connected)
            for event in connected.engine.events():
                on_event(event)
        except Exception as error:  # Any error is shown, then retried.
            on_problem(f"The Engine is not reachable: {error}")
        self._wait()

    def run(
        self,
        on_connected: Callable[[Connected], None],
        on_event: Callable[[Event], None],
        on_problem: Callable[[str], None],
    ) -> None:
        """For as long as Thoth runs."""
        while True:
            self.run_once(on_connected, on_event, on_problem)

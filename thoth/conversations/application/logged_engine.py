from thoth.conversations.ports import Logs
from thoth.engine import Engine
from thoth.picker import Reference


class LoggedEngine:
    """Any Engine, with what Thoth sends it and hears from it written to the
    Thoth log. ``ours`` is the sessions Thoth works in, shared by the logged
    Engine of each connect, as a reconnect keeps them running."""

    def __init__(self, engine: Engine, log: Logs, ours: set[str]) -> None:
        self._engine = engine
        self._log = log
        self._ours = ours

    def send(
        self, session: str, text: str, references: tuple[Reference, ...] = ()
    ) -> str:
        self._log.write("sent", session=session, text=text)
        return self._engine.send(session, text, references)

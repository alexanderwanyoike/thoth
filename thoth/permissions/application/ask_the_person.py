from thoth.engine import ToolRequested
from thoth.permissions.domain import Asking, Decision
from thoth.permissions.ports import Logs


class AskThePerson:
    """Holds each request for the person to answer on its card."""

    def __init__(self, log: Logs) -> None:
        self._log = log

    def request(self, requested: ToolRequested) -> Asking:
        self._log.write(
            "asked",
            session=requested.session,
            action=requested.action,
            resources=list(requested.resources),
        )
        return Asking(
            requested.session,
            requested.request,
            requested.action,
            requested.resources,
            requested.call,
            requested.patterns,
            requested.always,
            requested.named,
        )

    def came_into_force(self) -> list[Decision]:
        """What waits stays with the person."""
        return []

from thoth.engine import ToolRequested
from thoth.permissions.domain import Allowed, Decision
from thoth.permissions.ports import Allows, Logs


class AutoMode:
    """Allows each request once, without asking (CONTEXT.md)."""

    def __init__(self, harness: Allows, log: Logs) -> None:
        self._harness = harness
        self._log = log

    def request(self, requested: ToolRequested) -> Allowed:
        self._harness.allow_once(requested)
        self._log.write(
            "allowed",
            session=requested.session,
            action=requested.action,
            resources=list(requested.resources),
            by="auto mode",
        )
        return Allowed(
            requested.session, requested.action, requested.resources, requested.call
        )

    def came_into_force(self) -> list[Decision]:
        return self._harness.allow_waiting()

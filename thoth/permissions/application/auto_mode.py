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
        allowed = Allowed(
            requested.session, requested.action, requested.resources, requested.call
        )
        self._logged(allowed)
        return allowed

    def came_into_force(self) -> list[Decision]:
        decisions = self._harness.allow_waiting()
        for decision in decisions:
            if isinstance(decision, Allowed):
                self._logged(decision)
        return decisions

    def _logged(self, allowed: Allowed) -> None:
        self._log.write(
            "allowed",
            session=allowed.session,
            action=allowed.action,
            resources=list(allowed.resources),
            by="auto mode",
        )

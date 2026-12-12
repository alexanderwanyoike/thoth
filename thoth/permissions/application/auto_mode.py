from thoth.engine import ToolRequested
from thoth.permissions.application.ask_the_person import AskThePerson
from thoth.permissions.domain import Allowed, Decision
from thoth.permissions.ports import Allows, Logs


class AutoMode:
    """Allows each request once, without asking (CONTEXT.md); one for a tool
    with no Osiris name goes to the person, as it could be anything."""

    def __init__(self, harness: Allows, log: Logs, ask: AskThePerson) -> None:
        self._harness = harness
        self._log = log
        self._ask = ask

    def request(self, requested: ToolRequested) -> Decision:
        if not requested.named:
            return self._ask.request(requested)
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

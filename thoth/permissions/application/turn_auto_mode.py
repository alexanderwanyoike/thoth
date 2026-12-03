from thoth.permissions.application.policies import Policies
from thoth.permissions.domain import Decision
from thoth.permissions.ports import AutoModeSetting, RestartsTools


class TurnAutoMode:
    def __init__(
        self, setting: AutoModeSetting, harness: RestartsTools, policies: Policies
    ) -> None:
        self._setting = setting
        self._harness = harness
        self._policies = policies

    def turn(self, *, on: bool) -> list[Decision]:
        self.keep(on=on)
        return self.apply()

    def keep(self, *, on: bool) -> None:
        """Keep the person's choice; quick, so it can be kept in the order
        chosen."""
        self._setting.turn(on=on)

    def apply(self) -> list[Decision]:
        """Let the policy now in force answer what waits, then start the tool
        servers again: the Harness's own tools tell the model at start
        whether Auto mode is on."""
        freed = self._policies.current().came_into_force()
        self._harness.restart_tools_once_idle()
        return freed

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
        """Keep the person's choice and let the policy now in force answer
        what waits. The Harness's own tools tell the model at start whether
        Auto mode is on, so the tool servers start again."""
        self._setting.turn(on=on)
        self._harness.restart_tools_once_idle()
        return self._policies.current().came_into_force()

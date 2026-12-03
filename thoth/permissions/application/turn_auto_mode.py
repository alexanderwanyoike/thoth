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

    def keep(self, *, on: bool) -> None:
        self._setting.turn(on=on)

    def apply(self) -> list[Decision]:
        freed = self.free()
        self.restart()
        return freed

    def free(self) -> list[Decision]:
        """What waits, answered by the policy now in force."""
        return self._policies.current().came_into_force()

    def restart(self) -> None:
        """The Harness's own tools tell the model at start whether Auto mode
        is on, so the tool servers start again."""
        self._harness.restart_tools_once_idle()

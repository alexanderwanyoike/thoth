from collections.abc import Callable

from thoth.permissions import AutoModeSetting, Decision, TurnAutoMode


class InProcessAutoMode:
    def __init__(
        self,
        setting: AutoModeSetting,
        jobs: TurnAutoMode,
        report: Callable[[Decision], None],
    ) -> None:
        self._setting = setting
        self._jobs = jobs
        self._report = report

    def enabled(self) -> bool:
        return self._setting.auto_mode()

    def keep(self, *, on: bool) -> None:
        self._jobs.keep(on=on)

    def free(self) -> None:
        for decision in self._jobs.free():
            self._report(decision)

    def restart(self) -> None:
        self._jobs.restart()

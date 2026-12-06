from collections.abc import Callable

from thoth.permissions import AutoModeSetting, Decision, TurnAutoMode


class InProcessAutoMode:
    def __init__(
        self,
        setting: AutoModeSetting,
        jobs: TurnAutoMode,
        report: Callable[[Decision], None],
        start: Callable[[Callable[[], None]], None],
    ) -> None:
        self._setting = setting
        self._jobs = jobs
        self._report = report
        self._start = start

    def enabled(self) -> bool:
        return self._setting.auto_mode()

    def set(self, *, on: bool) -> None:
        self._jobs.keep(on=on)
        self._start(self._free)
        self._start(self._jobs.restart)

    def _free(self) -> None:
        for decision in self._jobs.free():
            self._report(decision)

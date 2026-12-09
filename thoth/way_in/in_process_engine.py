from collections.abc import Callable

from thoth.way_in.engine_state import EngineState
from thoth.way_in.report_source import ReportSource


class InProcessEngine:
    def __init__(
        self,
        reports: ReportSource[EngineState],
        report: Callable[[EngineState], None],
        start: Callable[[], None] = lambda: None,
    ) -> None:
        self._start = start
        self._reports = reports
        self._report = report
        self._state = EngineState(False, "Starting the Engine...", None, starting=True)

    def start(self) -> None:
        self._start()

    def state(self) -> EngineState:
        return self._state

    def subscribe(self, *subscribers: Callable[[EngineState], None]) -> None:
        self._reports.subscribe(*subscribers)

    def connected(self, pid: int | None) -> None:
        self._set(EngineState(True, "", pid))

    def unreachable(self, message: str) -> None:
        self._set(EngineState(False, message, None))

    def _set(self, state: EngineState) -> None:
        self._state = state
        self._report(state)

    def work_failed(self, error: Exception) -> None:
        if self._state.starting:
            self.unreachable(str(error))

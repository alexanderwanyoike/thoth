from collections.abc import Callable

from thoth.way_in.engine_state import EngineState
from thoth.way_in.report_source import ReportSource


class InProcessEngine:
    def __init__(
        self, reports: ReportSource[EngineState], report: Callable[[EngineState], None]
    ) -> None:
        self._reports = reports
        self._report = report
        self._state = EngineState(False, "Starting the Engine...", None)

    def state(self) -> EngineState:
        return self._state

    def subscribe(self, *subscribers: Callable[[EngineState], None]) -> None:
        self._reports.subscribe(*subscribers)

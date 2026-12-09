from collections.abc import Callable, Sequence

from thoth.programs import (
    ChangesRead,
    PreparedProgram,
    ProgramChange,
    ProgramJobs,
    ProgramState,
    ShowChanges,
)
from thoth.way_in.report_source import ReportSource


class InProcessPrograms:
    def __init__(
        self,
        programs: ProgramJobs,
        changes: ShowChanges,
        reports: ReportSource[ProgramChange],
    ) -> None:
        self._programs = programs
        self._changes = changes
        self._reports = reports

    def try_program(self, name: str) -> PreparedProgram | None:
        return self._programs.prepare_try(name)

    def state(self, name: str) -> ProgramState:
        return self._programs.state(name)

    def any_busy(self) -> bool:
        return self._programs.any_busy()

    def launched(self, name: str, launch_id: str, problem: str | None) -> bool:
        return self._programs.launched(name, launch_id, problem)

    def install(self, name: str) -> None:
        self._programs.install(name)

    def fix(self, name: str, label: str) -> str | None:
        return self._programs.fix(name, label)

    def read(self, commits: Sequence[tuple[str, str]]) -> ChangesRead:
        return self._changes.read(commits)

    def subscribe(self, *subscribers: Callable[[ProgramChange], None]) -> None:
        self._reports.subscribe(*subscribers)

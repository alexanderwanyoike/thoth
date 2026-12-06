"""Trying, installing and fixing a Program."""

import threading
from collections.abc import Callable

from thoth.programs.domain.change import ProgramChange
from thoth.programs.domain.prepared_program import PreparedProgram
from thoth.programs.domain.state import ProgramState
from thoth.programs.ports import Builds, Launcher, ProgramReports


class ProgramJobs:
    """Trying, installing and fixing a Program. Each job runs on the caller's
    thread and reports its card's status as it moves."""

    def __init__(
        self, builds: Builds, launcher: Launcher, reports: ProgramReports
    ) -> None:
        self._builds = builds
        self._launcher = launcher
        self._reports = reports
        self._states: dict[str, ProgramState] = {}
        self._lock = threading.Lock()

    def state(self, name: str) -> ProgramState:
        with self._lock:
            return self._states.get(name, ProgramState())

    def any_busy(self) -> bool:
        with self._lock:
            return any(state.busy is not None for state in self._states.values())

    def try_program(self, name: str) -> None:
        def build_and_launch() -> None:
            self._launcher.launch(*self._builds.prepare_try(name))

        self._run(name, "Building…", build_and_launch)

    def prepare_try(self, name: str) -> PreparedProgram | None:
        self._move(name, lambda state: state.started("Building…"))
        try:
            argv, folder = self._builds.prepare_try(name)
        except Exception as error:
            problem = str(error)
            self._move(name, lambda state: state.failed(problem))
            return None
        return PreparedProgram(tuple(argv), folder)

    def launched(self, name: str, problem: str | None) -> None:
        if problem is None:
            self._move(name, lambda state: state.finished())
        else:
            self._move(name, lambda state: state.failed(problem))

    def install(self, name: str) -> None:
        self._run(name, "Installing…", lambda: self._builds.install(name))

    def fix(self, name: str, label: str) -> str | None:
        """Clear the problem; what to ask Osiris to fix it. None when the
        Program has no problem, so there is nothing to ask."""
        with self._lock:
            state = self._states.get(name, ProgramState())
            problem = state.problem
            if problem is None:
                return None
            fixed = self._states[name] = state.fixed()
        self._reports.report(ProgramChange(name, fixed))
        return (
            f"{label} failed to build or start:\n\n```\n{problem}\n```\n\n"
            "Please fix it."
        )

    def _run(self, name: str, reason: str, work: Callable[[], object]) -> None:
        self._move(name, lambda state: state.started(reason))
        try:
            work()
        # Any error, LaunchFailed or a build's, is the card's problem to show.
        except Exception as error:
            problem = str(error)
            self._move(name, lambda state: state.failed(problem))
            return
        self._move(name, lambda state: state.finished())

    def _move(self, name: str, move: Callable[[ProgramState], ProgramState]) -> None:
        with self._lock:
            state = self._states[name] = move(self._states.get(name, ProgramState()))
        self._reports.report(ProgramChange(name, state))

"""Trying, installing and fixing a Program."""

import threading
from collections.abc import Callable
from uuid import uuid4

from thoth.programs.domain.change import ProgramChange
from thoth.programs.domain.prepared_program import PreparedProgram
from thoth.programs.domain.state import ProgramState
from thoth.programs.ports import Builds, ProgramReports


class ProgramJobs:
    """Trying, installing and fixing a Program. Each job runs on the caller's
    thread and reports its card's status as it moves."""

    def __init__(self, builds: Builds, reports: ProgramReports) -> None:
        self._builds = builds
        self._reports = reports
        self._states: dict[str, ProgramState] = {}
        self._pending_launches: dict[str, str] = {}
        self._lock = threading.Lock()

    def state(self, name: str) -> ProgramState:
        with self._lock:
            return self._states.get(name, ProgramState())

    def any_busy(self) -> bool:
        with self._lock:
            return any(state.busy is not None for state in self._states.values())

    def prepare_try(self, name: str) -> PreparedProgram | None:
        self._move(name, lambda state: state.started("Building…"))
        try:
            argv, folder = self._builds.prepare_try(name)
        except Exception as error:
            problem = str(error)
            self._move(name, lambda state: state.failed(problem))
            return None
        plan = PreparedProgram(tuple(argv), folder, uuid4().hex)
        with self._lock:
            self._pending_launches[name] = plan.launch_id
        return plan

    def launched(self, name: str, launch_id: str, problem: str | None) -> bool:
        with self._lock:
            if self._pending_launches.get(name) != launch_id:
                return False
            del self._pending_launches[name]
            state = self._states[name]
            updated = state.finished() if problem is None else state.failed(problem)
            self._states[name] = updated
        self._reports.report(ProgramChange(name, updated))
        return True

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

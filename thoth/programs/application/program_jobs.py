"""Trying, installing and fixing a Program."""

import threading
import time
from collections.abc import Callable
from uuid import uuid4

from thoth.programs.domain.change import ProgramChange
from thoth.programs.domain.prepared_program import PreparedProgram
from thoth.programs.domain.state import ProgramState
from thoth.programs.ports import Builds, ProgramReports

#: How long a try waits for its Screen to say how the launch went.
LAUNCH_WAIT = 120.0


class ProgramJobs:
    """Trying, installing and fixing a Program. Each job runs on the caller's
    thread and reports its card's status as it moves."""

    def __init__(
        self,
        builds: Builds,
        reports: ProgramReports,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._builds = builds
        self._reports = reports
        self._clock = clock
        self._states: dict[str, ProgramState] = {}
        #: Each try waiting on its Screen: its launch id and when it gives up.
        self._pending_launches: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def state(self, name: str) -> ProgramState:
        self._let_go()
        with self._lock:
            return self._states.get(name, ProgramState())

    def any_busy(self) -> bool:
        self._let_go()
        with self._lock:
            return any(state.busy is not None for state in self._states.values())

    def _let_go(self) -> None:
        """Release the Programs whose Screen never said how the launch went."""
        now = self._clock()
        with self._lock:
            lapsed = [
                name
                for name, (_, until) in self._pending_launches.items()
                if until <= now
            ]
            for name in lapsed:
                del self._pending_launches[name]
                self._states[name] = self._states[name].finished()
        for name in lapsed:
            self._reports.report(ProgramChange(name, ProgramState()))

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
            self._pending_launches[name] = (
                plan.launch_id,
                self._clock() + LAUNCH_WAIT,
            )
        return plan

    def launched(self, name: str, launch_id: str, problem: str | None) -> bool:
        with self._lock:
            pending = self._pending_launches.get(name)
            if pending is None or pending[0] != launch_id:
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

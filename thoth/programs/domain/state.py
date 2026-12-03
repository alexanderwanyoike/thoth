from dataclasses import dataclass

from thoth.programs.domain.busy import ProgramBusy


@dataclass(frozen=True)
class ProgramState:
    """What a Program's card shows. It is ready, busy with a reason, or
    failed with a problem, and it moves only as a build or an install
    allows."""

    busy: str | None = None
    problem: str | None = None

    def __post_init__(self) -> None:
        if self.busy is not None and self.problem is not None:
            raise ValueError("A Program is busy or failed, not both")

    def started(self, reason: str) -> ProgramState:
        if self.busy is not None:
            raise ProgramBusy(self.busy)
        return ProgramState(busy=reason)

    def finished(self) -> ProgramState:
        self._must_be_busy()
        return ProgramState()

    def failed(self, problem: str) -> ProgramState:
        self._must_be_busy()
        return ProgramState(problem=problem)

    def fixed(self) -> ProgramState:
        if self.problem is None:
            raise ValueError("Only a failed Program can be fixed")
        return ProgramState()

    def _must_be_busy(self) -> None:
        if self.busy is None:
            raise ValueError("Only a busy Program can finish or fail")

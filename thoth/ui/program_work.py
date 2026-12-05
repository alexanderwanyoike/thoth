"""What the window asks of the Programs' use cases."""

from collections.abc import Sequence
from typing import Protocol

from thoth.programs import ChangesRead, ProgramState, WentBack


class ProgramWork(Protocol):
    def state(self, name: str) -> ProgramState: ...

    def any_busy(self) -> bool: ...

    def try_program(self, name: str) -> None: ...

    def install(self, name: str) -> None: ...

    def fix(self, name: str, label: str) -> str | None:
        """Clear the problem; what to ask Osiris to fix it, if it had one."""
        ...


class ChangesWork(Protocol):
    def read(self, commits: Sequence[tuple[str, str]]) -> ChangesRead: ...


class BackWork(Protocol):
    def go_back(self, session: str, message: str, questions: int) -> WentBack: ...

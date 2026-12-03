"""What the window asks of the Programs' use cases."""

from typing import Protocol

from thoth.programs import ProgramState


class ProgramWork(Protocol):
    def state(self, name: str) -> ProgramState: ...

    def any_busy(self) -> bool: ...

    def try_program(self, name: str) -> None: ...

    def install(self, name: str) -> None: ...

    def fix(self, name: str, label: str) -> str | None:
        """Clear the problem; what to ask Osiris to fix it, if it had one."""
        ...

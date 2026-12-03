"""What the programs module needs from outside: Osiris's Programs, a way to
start one, and where its card's status is reported."""

from pathlib import Path
from typing import Protocol

from thoth.programs.domain.state import ProgramState


class Builds(Protocol):
    def prepare_try(self, name: str) -> tuple[list[str], Path]:
        """Build the source if it needs it; the argv and folder to run it in."""
        ...

    def install(self, name: str) -> str:
        """Install the latest commit; the commit installed."""
        ...


class Launcher(Protocol):
    def launch(self, argv: list[str], folder: Path) -> None:
        """Start a Program and leave it running; LaunchFailed if it cannot."""
        ...


class ProgramReports(Protocol):
    def report(self, name: str, state: ProgramState) -> None: ...

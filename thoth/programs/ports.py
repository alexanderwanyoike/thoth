"""What the programs module needs from outside: Osiris's Programs, a way to
start one, where its card's status is reported, and the log Go back writes
to."""

from datetime import datetime
from pathlib import Path
from typing import Protocol

from thoth.engine import PastTurn, Revert
from thoth.programs.domain.change import ProgramChange
from thoth.programs.domain.program import Program


class Builds(Protocol):
    def prepare_try(self, name: str) -> tuple[list[str], Path]:
        """Build the source if it needs it; the argv and folder to run it in."""
        ...

    def install(self, name: str) -> str:
        """Install the latest commit; the commit installed."""
        ...


class ProgramCatalog(Protocol):
    """The Programs in ~/Code, as the window shows them."""

    def programs(self) -> list[Program]: ...

    def files(self, name: str) -> list[Path]:
        """Its source files, relative to its folder; NoSuchProgram if it is
        none."""
        ...

    def label(self, name: str) -> str:
        """Its label, or the folder's name when it is no Program."""
        ...

    def commits_since(self, name: str, since: datetime) -> list[tuple[str, str]]:
        """Commits made since ``since`` other than by Osiris's tools; none for
        a folder gone or never a Program."""
        ...


class Launcher(Protocol):
    def launch(self, argv: list[str], folder: Path) -> None:
        """Start a Program and leave it running; LaunchFailed if it cannot."""
        ...


class ProgramReports(Protocol):
    def report(self, change: ProgramChange) -> None: ...


class ProgramHistory(Protocol):
    """Osiris's Programs, as their git history."""

    def held(self, name: str, commits: list[str]) -> list[str]:
        """Those of ``commits`` a branch holds."""
        ...

    def patch(self, name: str, commit: str) -> str: ...


class Logs(Protocol):
    def write(self, kind: str, **fields: object) -> None: ...


class GoesBack(Protocol):
    """The Harness, as going back uses it."""

    def go_back(self, session: str, message: str) -> Revert | None:
        """None while the session is still answering."""
        ...

    def resume(self, session: str) -> list[PastTurn]: ...

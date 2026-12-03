from dataclasses import dataclass

from thoth.programs.domain.state import ProgramState


@dataclass(frozen=True)
class ProgramChange:
    """A Program's card has a new status."""

    name: str
    state: ProgramState

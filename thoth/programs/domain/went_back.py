from dataclasses import dataclass

from thoth.programs.domain.back_outcome import BackOutcome


@dataclass(frozen=True)
class WentBack:
    """What came of going back: the Conversation as it was before, or why
    not."""

    outcome: BackOutcome
    past: object = None
    error: str = ""

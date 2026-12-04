from dataclasses import dataclass

from thoth.conversations.domain.turn import Turn


@dataclass(frozen=True)
class NotSent:
    """The Engine refused the question shown as ``turn``; why."""

    turn: Turn
    error: str

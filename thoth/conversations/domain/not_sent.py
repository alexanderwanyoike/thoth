from dataclasses import dataclass

from thoth.conversation import Turn


@dataclass(frozen=True)
class NotSent:
    """The Engine refused the question shown as ``turn``; why."""

    turn: Turn
    error: str

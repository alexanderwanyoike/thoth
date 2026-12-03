from dataclasses import dataclass


@dataclass(frozen=True)
class NotSent:
    """The Engine refused a question; why."""

    error: str

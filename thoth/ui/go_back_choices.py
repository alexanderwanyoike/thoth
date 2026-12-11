"""Editing a question and trying its answer again, both by going back."""

from collections.abc import Callable
from dataclasses import dataclass

from thoth.conversations import Turn


def _never(_turn: Turn) -> bool:
    return False


def _no_reason() -> str:
    return ""


@dataclass(frozen=True)
class GoBackChoices:
    """What each does, and whether a turn offers it now; with no action, the
    button is not shown."""

    edit: Callable[[Turn], None] | None = None
    try_again: Callable[[Turn], None] | None = None
    may_go_back: Callable[[Turn], bool] = _never
    may_try_again: Callable[[Turn], bool] = _never
    #: Why the Conversation offers neither, or nothing when it may.
    why_not: Callable[[], str] = _no_reason

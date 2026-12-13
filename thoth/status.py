"""Each Conversation's status at a glance in the sidebar (#152): whether it is
working, waiting for the person, or done and not yet read."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from enum import Enum


class Status(Enum):
    WORKING = "Working"
    WAITING = "Waiting for you"
    DONE = "Done"


def most_urgent(statuses: Iterable[Status | None]) -> Status | None:
    """Waiting comes first: an answer held for the person is still running."""
    present = set(statuses)
    for status in (Status.WAITING, Status.WORKING, Status.DONE):
        if status in present:
            return status
    return None


def status_of(
    session: str,
    *,
    running: Collection[str],
    waiting: Collection[str],
    unread: Collection[str],
) -> Status | None:
    return most_urgent(
        (
            Status.WORKING if session in running else None,
            Status.WAITING if session in waiting else None,
            Status.DONE if session in unread else None,
        )
    )

from dataclasses import dataclass

from thoth.engine import Past


@dataclass(frozen=True)
class HistoryRead:
    """The past Conversations, newest first, and those just moved into a
    Project."""

    pasts: list[Past]
    moved: frozenset[str]

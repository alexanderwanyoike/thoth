"""What runs when an admin password request comes in."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Running:
    """The processes of the Engines connected, and the session of the
    Conversation whose command runs sudo. Both are read when a request comes
    in, and either may not be known then."""

    engines: frozenset[int]
    session: str | None

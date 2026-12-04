"""What runs when an admin password request comes in."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Running:
    """The Engine's process, and the session of the Conversation whose
    command runs sudo, if any: both read when a request comes in."""

    engine: int | None
    session: str | None

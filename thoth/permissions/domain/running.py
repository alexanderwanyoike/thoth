"""What runs when an admin password request comes in."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Running:
    """The person's uid, the Engine's process, and the session whose command
    runs sudo, if any: what a request is judged against."""

    uid: int
    engine: int | None
    session: str | None

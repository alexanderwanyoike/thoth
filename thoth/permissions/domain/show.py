"""The verdict on an admin password request to show in a Conversation."""

from __future__ import annotations

from dataclasses import dataclass

from thoth.permissions.domain.admin_request import Request


@dataclass(frozen=True)
class Show:
    """An admin password card, in the Conversation ``session``."""

    request: Request
    session: str

"""The verdict on a genuine admin password request from outside a Conversation."""

from __future__ import annotations

from dataclasses import dataclass

from thoth.permissions.domain.admin_request import AdminRequest


@dataclass(frozen=True)
class NotTheAgents:
    """A genuine request, but not from a Conversation: the helper asks itself."""

    request: AdminRequest

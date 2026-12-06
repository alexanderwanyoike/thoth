"""What the admin password card says, decided without GTK (Osiris ADR
0018). What the command is and how it is labelled is decided in
the permissions module."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from math import ceil

from thoth.permissions import AdminRequest


@dataclass(frozen=True)
class AdminView:
    heading: str
    command: str
    note: str | None
    expiry: str | None = None


def admin_view(
    request: AdminRequest,
    *,
    asker: str = "Osiris",
    clock: Callable[[], float] = time.monotonic,
) -> AdminView:
    whom = "" if request.user == "root" else f" as {request.user}"
    return AdminView(
        f"{asker} needs your password to run{whom}:",
        request.shown,
        request.note,
        expiry_text(request.expires_at, clock)
        if request.expires_at is not None
        else None,
    )


def password_given(text: str) -> str | None:
    """An empty entry is no answer."""
    return text or None


def expiry_text(expires_at: float, clock: Callable[[], float]) -> str | None:
    left = expires_at - clock()
    return f"Expires in {ceil(left / 60)} min" if left > 0 else None

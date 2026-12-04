"""What the admin password card says, decided without GTK (Osiris ADR
0018). What the command is and how it is labelled is decided in
the permissions module."""

from dataclasses import dataclass

from thoth.permissions import AdminRequest


@dataclass(frozen=True)
class AdminView:
    heading: str
    command: str
    note: str | None


def admin_view(request: AdminRequest, *, asker: str = "Osiris") -> AdminView:
    whom = "" if request.user == "root" else f" as {request.user}"
    return AdminView(
        f"{asker} needs your password to run{whom}:", request.shown, request.note
    )


def password_given(text: str) -> str | None:
    """An empty entry is no answer."""
    return text or None

from typing import Literal

from thoth.permissions import AdminRequest
from thoth.way_in.typed_form import TypedForm


class AdminForm(TypedForm[Literal["admin"]]):
    command: list[str]
    user: str
    shell: bool
    expires_at: float | None


def encode_admin(request: AdminRequest) -> AdminForm:
    return {
        "type": "admin",
        "command": list(request.command),
        "user": request.user,
        "shell": request.shell,
        "expires_at": request.expires_at,
    }


def decode_admin(form: AdminForm) -> AdminRequest:
    return AdminRequest(
        tuple(form["command"]), form["user"], form["shell"], form["expires_at"]
    )

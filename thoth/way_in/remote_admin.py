from typing import Literal

from thoth.permissions import AdminRequest, minutes_left
from thoth.way_in.typed_form import TypedForm


class RemoteAdminForm(TypedForm[Literal["approve_on_box"]]):
    message: Literal["Approve on the box"]
    minutes_left: int


def encode_remote_admin(request: AdminRequest, now: float) -> RemoteAdminForm:
    return remote_admin_form(request.expires_at, now)


def remote_admin_form(deadline: float | None, now: float) -> RemoteAdminForm:
    return {
        "type": "approve_on_box",
        "message": "Approve on the box",
        "minutes_left": minutes_left(deadline, now),
    }

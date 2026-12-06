from math import ceil
from typing import Literal

from thoth.permissions import AdminRequest
from thoth.way_in.typed_form import TypedForm


class RemoteAdminForm(TypedForm[Literal["approve_on_box"]]):
    message: Literal["Approve on the box"]
    minutes_left: int


def encode_remote_admin(request: AdminRequest, now: float) -> RemoteAdminForm:
    remaining = (
        0
        if request.expires_at is None
        else max(0, ceil((request.expires_at - now) / 60))
    )
    return {
        "type": "approve_on_box",
        "message": "Approve on the box",
        "minutes_left": remaining,
    }

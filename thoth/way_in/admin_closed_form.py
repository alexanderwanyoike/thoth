from typing import Literal

from thoth.conversations import AdminClosed
from thoth.way_in.typed_form import TypedForm


class AdminClosedForm(TypedForm[Literal["admin_closed"]]):
    session: str
    expired: bool


def encode_admin_closed(change: AdminClosed) -> AdminClosedForm:
    return {
        "type": "admin_closed",
        "session": change.session,
        "expired": change.expired,
    }


def decode_admin_closed(form: AdminClosedForm) -> AdminClosed:
    return AdminClosed(form["session"], form["expired"])

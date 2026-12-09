from typing import Literal

from thoth.conversations import AdminOpened
from thoth.way_in.admin import AdminForm, decode_admin, encode_admin
from thoth.way_in.typed_form import TypedForm


class AdminOpenedForm(TypedForm[Literal["admin_opened"]]):
    session: str
    request: AdminForm


def encode_admin_opened(change: AdminOpened) -> AdminOpenedForm:
    return {
        "type": "admin_opened",
        "session": change.session,
        "request": encode_admin(change.request),
    }


def decode_admin_opened(form: AdminOpenedForm) -> AdminOpened:
    return AdminOpened(form["session"], decode_admin(form["request"]))

from typing import Literal

from thoth.permissions import Allowed
from thoth.way_in.typed_form import TypedForm


class AllowedForm(TypedForm[Literal["allowed"]]):
    session: str
    action: str
    resources: list[str]
    call: str


def encode_allowed(event: Allowed) -> AllowedForm:
    return {
        "type": "allowed",
        "session": event.session,
        "action": event.action,
        "resources": list(event.resources),
        "call": event.call,
    }


def decode_allowed(form: AllowedForm) -> Allowed:
    return Allowed(
        form["session"], form["action"], tuple(form["resources"]), form["call"]
    )

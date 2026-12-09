from typing import Literal

from thoth.permissions import Refused
from thoth.way_in.typed_form import TypedForm


class RefusedForm(TypedForm[Literal["refused"]]):
    session: str
    action: str
    resources: list[str]
    call: str
    reason: str


def encode_refused(event: Refused) -> RefusedForm:
    return {
        "type": "refused",
        "session": event.session,
        "action": event.action,
        "resources": list(event.resources),
        "call": event.call,
        "reason": event.reason,
    }


def decode_refused(form: RefusedForm) -> Refused:
    return Refused(
        form["session"],
        form["action"],
        tuple(form["resources"]),
        form["call"],
        form["reason"],
    )

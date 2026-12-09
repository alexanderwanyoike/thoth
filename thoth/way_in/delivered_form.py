from typing import Literal

from thoth.engine import Delivered
from thoth.way_in.typed_form import TypedForm


class DeliveredForm(TypedForm[Literal["delivered"]]):
    session: str
    message: str


def encode_delivered(event: Delivered) -> DeliveredForm:
    return {
        "type": "delivered",
        "session": event.session,
        "message": event.message,
    }


def decode_delivered(form: DeliveredForm) -> Delivered:
    return Delivered(form["session"], form["message"])

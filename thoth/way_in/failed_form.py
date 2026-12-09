from typing import Literal

from thoth.engine import Failed
from thoth.way_in.typed_form import TypedForm


class FailedForm(TypedForm[Literal["failed"]]):
    session: str
    message: str


def encode_failed(event: Failed) -> FailedForm:
    return {
        "type": "failed",
        "session": event.session,
        "message": event.message,
    }


def decode_failed(form: FailedForm) -> Failed:
    return Failed(form["session"], form["message"])

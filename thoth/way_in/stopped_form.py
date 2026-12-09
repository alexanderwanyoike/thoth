from typing import Literal

from thoth.engine import Stopped
from thoth.way_in.typed_form import TypedForm


class StoppedForm(TypedForm[Literal["stopped"]]):
    session: str


def encode_stopped(event: Stopped) -> StoppedForm:
    return {
        "type": "stopped",
        "session": event.session,
    }


def decode_stopped(form: StoppedForm) -> Stopped:
    return Stopped(form["session"])

from typing import Literal

from thoth.engine import Finished
from thoth.way_in.typed_form import TypedForm


class FinishedForm(TypedForm[Literal["finished"]]):
    session: str


def encode_finished(event: Finished) -> FinishedForm:
    return {
        "type": "finished",
        "session": event.session,
    }


def decode_finished(form: FinishedForm) -> Finished:
    return Finished(form["session"])

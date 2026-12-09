from typing import Literal

from thoth.engine import Text
from thoth.way_in.typed_form import TypedForm


class TextForm(TypedForm[Literal["text"]]):
    session: str
    delta: str


def encode_text(event: Text) -> TextForm:
    return {
        "type": "text",
        "session": event.session,
        "delta": event.delta,
    }


def decode_text(form: TextForm) -> Text:
    return Text(form["session"], form["delta"])

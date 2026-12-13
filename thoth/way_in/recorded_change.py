from typing import Literal, NotRequired

from thoth.log import Change
from thoth.way_in.typed_form import TypedForm


class RecordedChangeForm(TypedForm[Literal["recorded_change"]]):
    summary: str
    undo: dict[str, str] | None
    program: str | None
    #: Left out by a service from before pictures were shown, so either side
    #: reads the other.
    picture: NotRequired[str | None]


def encode_recorded_change(change: Change) -> RecordedChangeForm:
    return {
        "type": "recorded_change",
        "summary": change.summary,
        "undo": dict(change.undo) if change.undo is not None else None,
        "program": change.program,
        "picture": change.picture,
    }


def decode_recorded_change(form: RecordedChangeForm) -> Change:
    picture = form.get("picture")
    return Change(
        form["summary"],
        form["undo"],
        form["program"],
        picture if isinstance(picture, str) else None,
    )

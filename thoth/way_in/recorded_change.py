from typing import Literal

from thoth.log import Change
from thoth.way_in.typed_form import TypedForm


class RecordedChangeForm(TypedForm[Literal["recorded_change"]]):
    summary: str
    undo: dict[str, str] | None
    program: str | None


def encode_recorded_change(change: Change) -> RecordedChangeForm:
    return {
        "type": "recorded_change",
        "summary": change.summary,
        "undo": dict(change.undo) if change.undo is not None else None,
        "program": change.program,
    }


def decode_recorded_change(form: RecordedChangeForm) -> Change:
    return Change(form["summary"], form["undo"], form["program"])

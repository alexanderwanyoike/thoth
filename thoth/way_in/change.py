from typing import Literal

from thoth.conversations import AnswerRecorded, Change
from thoth.engine import (
    Answered,
    Delivered,
    FormAsked,
    Text,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.permissions import Allowed, Asking, Refused
from thoth.way_in.answer_event import AnswerEventForm, decode_answer, encode_answer
from thoth.way_in.approval import ApprovalForm, decode_approval, encode_approval
from thoth.way_in.decision_event import (
    DecisionEventForm,
    decode_decision,
    encode_decision,
)
from thoth.way_in.ending_event import EndingEventForm, decode_ending, encode_ending
from thoth.way_in.form import CardForm, decode_form, encode_form
from thoth.way_in.tool_event import ToolEventForm, decode_tool, encode_tool
from thoth.way_in.typed_form import TypedForm

type EventForm = (
    ToolEventForm
    | DecisionEventForm
    | AnswerEventForm
    | EndingEventForm
    | ApprovalForm
    | CardForm
)


class ChangeForm(TypedForm[Literal["change"]]):
    sequence: int
    event: EventForm


def _event(change: Change) -> EventForm:
    if isinstance(change, Asking):
        return encode_approval(change)
    if isinstance(change, FormAsked):
        return encode_form(change)
    if isinstance(change, ToolCalled | ToolFinished | ToolRequested):
        return encode_tool(change)
    if isinstance(change, Allowed | Refused):
        return encode_decision(change)
    if isinstance(change, Text | Answered | Delivered | AnswerRecorded):
        return encode_answer(change)
    return encode_ending(change)


def encode_change(change: Change, sequence: int) -> ChangeForm:
    return {"type": "change", "sequence": sequence, "event": _event(change)}


def _read_event(form: EventForm) -> Change:
    if form["type"] == "approval":
        return decode_approval(form)
    if form["type"] == "form":
        return decode_form(form)
    if form["type"] in ("tool_called", "tool_finished", "tool_requested"):
        return decode_tool(form)
    if form["type"] in ("allowed", "refused"):
        return decode_decision(form)
    if form["type"] in ("text", "answered", "delivered", "answer_recorded"):
        return decode_answer(form)
    if form["type"] in ("finished", "stopped", "failed"):
        return decode_ending(form)
    raise ValueError("Unknown Conversation change")


def decode_change(form: ChangeForm) -> tuple[Change, int]:
    return _read_event(form["event"]), form["sequence"]

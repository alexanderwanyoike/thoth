from typing import Literal

from thoth.conversations import (
    AdminClosed,
    AdminOpened,
    AnswerRecorded,
    Change,
    ConversationRefreshed,
    FormResolved,
    FormSubmitting,
)
from thoth.engine import (
    Answered,
    Delivered,
    FormAsked,
    PlanUsed,
    Text,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.permissions import Allowed, Asking, Refused
from thoth.way_in.answer_event import AnswerEventForm, decode_answer, encode_answer
from thoth.way_in.card_event import CardEventForm, decode_card_event, encode_card_event
from thoth.way_in.decision_event import (
    DecisionEventForm,
    decode_decision,
    encode_decision,
)
from thoth.way_in.ending_event import EndingEventForm, decode_ending, encode_ending
from thoth.way_in.tool_event import ToolEventForm, decode_tool, encode_tool
from thoth.way_in.typed_form import TypedForm


class RefreshedForm(TypedForm[Literal["conversation_refreshed"]]):
    session: str
    history: bool
    removed: bool


type EventForm = (
    RefreshedForm
    | ToolEventForm
    | DecisionEventForm
    | AnswerEventForm
    | EndingEventForm
    | CardEventForm
)


class ChangeForm(TypedForm[Literal["change"]]):
    sequence: int
    event: EventForm


def _event(change: Change) -> EventForm:
    if isinstance(change, ConversationRefreshed):
        return {
            "type": "conversation_refreshed",
            "session": change.session,
            "history": change.history,
            "removed": change.removed,
        }
    if isinstance(
        change,
        Asking | FormAsked | AdminOpened | AdminClosed | FormResolved | FormSubmitting,
    ):
        return encode_card_event(change)
    if isinstance(change, ToolCalled | ToolFinished | ToolRequested):
        return encode_tool(change)
    if isinstance(change, Allowed | Refused):
        return encode_decision(change)
    if isinstance(change, Text | Answered | Delivered | AnswerRecorded | PlanUsed):
        return encode_answer(change)
    return encode_ending(change)


def encode_change(change: Change, sequence: int) -> ChangeForm:
    return {"type": "change", "sequence": sequence, "event": _event(change)}


def _read_event(form: EventForm) -> Change:
    if form["type"] == "conversation_refreshed":
        return ConversationRefreshed(form["session"], form["history"], form["removed"])
    if form["type"] in (
        "approval",
        "form",
        "admin_opened",
        "admin_closed",
        "form_resolved",
        "form_submitting",
    ):
        return decode_card_event(form)
    if form["type"] in ("tool_called", "tool_finished", "tool_requested"):
        return decode_tool(form)
    if form["type"] in ("allowed", "refused"):
        return decode_decision(form)
    if form["type"] in (
        "text",
        "answered",
        "delivered",
        "answer_recorded",
        "plan_used",
    ):
        return decode_answer(form)
    if form["type"] in ("finished", "stopped", "failed"):
        return decode_ending(form)
    raise ValueError("Unknown Conversation change")


def decode_change(form: ChangeForm) -> tuple[Change, int]:
    return _read_event(form["event"]), form["sequence"]

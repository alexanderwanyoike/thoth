from collections.abc import Callable
from dataclasses import asdict
from typing import Literal, cast

from thoth.conversations import AnswerRecorded, Change
from thoth.engine import (
    Answered,
    Delivered,
    Failed,
    Finished,
    FormAsked,
    Stopped,
    Text,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.permissions import Allowed, Asking, Refused
from thoth.way_in.approval import ApprovalForm, decode_approval, encode_approval
from thoth.way_in.form import CardForm, decode_form, encode_form
from thoth.way_in.model import ModelForm, decode_model, encode_model
from thoth.way_in.tokens import TokensForm, decode_tokens, encode_tokens
from thoth.way_in.typed_form import TypedForm


class ChangeForm(TypedForm[Literal["change"]]):
    sequence: int
    event: dict[str, object]


_SIMPLE: dict[str, type[Change]] = {
    "text": Text,
    "tool_called": ToolCalled,
    "tool_requested": ToolRequested,
    "tool_finished": ToolFinished,
    "delivered": Delivered,
    "finished": Finished,
    "stopped": Stopped,
    "failed": Failed,
    "allowed": Allowed,
    "refused": Refused,
    "answer_recorded": AnswerRecorded,
}
_TAGS = {kind: tag for tag, kind in _SIMPLE.items()}


def _event(change: Change) -> dict[str, object]:
    if isinstance(change, Asking):
        return dict(encode_approval(change))
    if isinstance(change, FormAsked):
        return dict(encode_form(change))
    if isinstance(change, Answered):
        return {
            "type": "answered",
            "session": change.session,
            "model": encode_model(change.model),
            "tokens": encode_tokens(change.tokens),
            "cost": change.cost,
        }
    fields: dict[str, object] = asdict(change)
    for key in ("resources", "patterns"):
        if isinstance(values := fields.get(key), tuple):
            fields[key] = list(values)
    return {"type": _TAGS[type(change)], **fields}


def encode_change(change: Change, sequence: int) -> ChangeForm:
    return {"type": "change", "sequence": sequence, "event": _event(change)}


def _read_event(fields: dict[str, object]) -> Change:
    kind = fields["type"]
    if kind == "approval":
        return decode_approval(cast(ApprovalForm, fields))
    if kind == "form":
        return decode_form(cast(CardForm, fields))
    if kind == "answered":
        return Answered(
            cast(str, fields["session"]),
            decode_model(cast(ModelForm, fields["model"])),
            decode_tokens(cast(TokensForm, fields["tokens"])),
            cast(float, fields["cost"]),
        )
    arguments = {key: value for key, value in fields.items() if key != "type"}
    for key in ("resources", "patterns"):
        if isinstance(values := arguments.get(key), list):
            arguments[key] = tuple(values)
    make = cast(Callable[..., Change], _SIMPLE[cast(str, kind)])
    return make(**arguments)


def decode_change(form: ChangeForm) -> tuple[Change, int]:
    return _read_event(form["event"]), form["sequence"]

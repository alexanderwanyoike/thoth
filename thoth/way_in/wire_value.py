from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path
from typing import cast

from thoth.conversations import Conversation, HistoryRead
from thoth.engine import FormAsked, Past
from thoth.permissions import Asking
from thoth.way_in.approval import ApprovalForm, decode_approval, encode_approval
from thoth.way_in.conversation import (
    ConversationForm,
    decode_conversation,
    encode_conversation,
)
from thoth.way_in.form import CardForm, decode_form, encode_form
from thoth.way_in.history import HistoryForm, decode_history, encode_history
from thoth.way_in.history_read import (
    HistoryReadForm,
    decode_history_read,
    encode_history_read,
)
from thoth.way_in.rpc_message import Message
from thoth.way_in.wire_records import ENUM_TAG, ENUMS, RECORD_TAG, RECORDS
from thoth.way_in.wire_types import checked_record


def encode_value(value: object) -> object:
    if isinstance(value, (Conversation, Asking, FormAsked, HistoryRead, Past)):
        return _encode_domain(value)
    if type(value) in (str, int, float, bool, type(None)):
        return value
    if isinstance(value, Path):
        return {"type": "path", "value": str(value)}
    return _encode_collection(value)


def _encode_domain(
    value: Conversation | Asking | FormAsked | HistoryRead | Past,
) -> object:
    if isinstance(value, Conversation):
        return encode_conversation(value, 0)
    if isinstance(value, Asking):
        return encode_approval(value)
    if isinstance(value, FormAsked):
        return encode_form(value)
    if isinstance(value, HistoryRead):
        return encode_history_read(value, {})
    return encode_history(value, None)


def _encode_collection(value: object) -> object:
    if isinstance(value, Enum) and type(value) in ENUM_TAG:
        return {"type": ENUM_TAG[type(value)], "value": value.value}
    if isinstance(value, list):
        return {"type": "list", "items": [encode_value(each) for each in value]}
    if isinstance(value, tuple):
        return {"type": "tuple", "items": [encode_value(each) for each in value]}
    if isinstance(value, frozenset):
        return {"type": "set", "items": [encode_value(each) for each in sorted(value)]}
    if isinstance(value, dict):
        return {
            "type": "map",
            "items": {key: encode_value(each) for key, each in value.items()},
        }
    if (
        is_dataclass(value)
        and not isinstance(value, type)
        and type(value) in RECORD_TAG
    ):
        return {
            "type": RECORD_TAG[type(value)],
            "fields": {
                field.name: encode_value(getattr(value, field.name))
                for field in fields(value)
            },
        }
    raise ValueError("Unsupported Way in value")


def decode_value(value: object) -> object:
    if type(value) in (str, int, float, bool, type(None)):
        return value
    if not isinstance(value, dict):
        raise ValueError("Invalid Way in value")
    form: Message = value
    tag = form.get("type")
    if not isinstance(tag, str):
        raise ValueError("Missing Way in type")
    if tag in ("conversation", "approval", "form", "history_read", "history_entry"):
        return _decode_domain(tag, form)
    return _decode_form(tag, form)


def _decode_domain(tag: str, form: Message) -> object:
    if tag == "conversation":
        return decode_conversation(cast(ConversationForm, form))[0]
    if tag == "approval":
        return decode_approval(cast(ApprovalForm, form))
    if tag == "form":
        return decode_form(cast(CardForm, form))
    if tag == "history_read":
        return decode_history_read(cast(HistoryReadForm, form))
    return decode_history(cast(HistoryForm, form))[0]


def _decode_form(tag: str, form: Message) -> object:
    if tag == "path" and isinstance(path := form.get("value"), str):
        return Path(path)
    if tag in ("tuple", "set", "list") and isinstance(items := form.get("items"), list):
        decoded = tuple(decode_value(each) for each in items)
        if tag == "list":
            return list(decoded)
        return decoded if tag == "tuple" else frozenset(decoded)
    if tag == "map" and isinstance(mapping := form.get("items"), dict):
        return {key: decode_value(each) for key, each in mapping.items()}
    if tag in RECORDS and isinstance(record := form.get("fields"), dict):
        return checked_record(
            RECORDS[tag], {key: decode_value(each) for key, each in record.items()}
        )
    if tag in ENUMS:
        constructor = cast(type[Enum], ENUMS[tag])
        return constructor(form["value"])
    raise ValueError("Unknown Way in value")


def arguments(*values: object) -> Message:
    return {"type": "arguments", "items": [encode_value(each) for each in values]}


def decode_arguments(params: Message) -> list[object]:
    items = params.get("items")
    if params.get("type") != "arguments" or not isinstance(items, list):
        raise ValueError("Invalid arguments")
    return [decode_value(each) for each in items]

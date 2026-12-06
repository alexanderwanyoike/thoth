import json

import pytest

from thoth.conversations import AnswerRecorded, Change
from thoth.engine import (
    Answered,
    Choice,
    Delivered,
    Failed,
    Finished,
    FormAsked,
    FormField,
    ModelRef,
    Stopped,
    Text,
    Tokens,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.permissions import Allowed, Asking, Refused
from thoth.way_in import decode_change, encode_change


@pytest.mark.parametrize(
    "change",
    [
        Text("ses_1", "hello"),
        ToolCalled("ses_1", "call", {"paths": ["a", "b"]}, True, "read"),
        ToolRequested("ses_1", "request", "read", ("a", "b"), "call", ("*",)),
        ToolFinished("ses_1", "call", "output", "error", 1),
        FormAsked(
            "ses_1",
            "form",
            (FormField("name", "Name", "Which?", (Choice("a", "A"),), True, True),),
        ),
        Delivered("ses_1", "message"),
        Answered("ses_1", ModelRef("provider", "model"), Tokens(1, 2, 3, 4, 5), 0.25),
        Finished("ses_1"),
        Stopped("ses_1"),
        Failed("ses_1", "error"),
        Allowed("ses_1", "read", ("a", "b"), "call"),
        Refused("ses_1", "read", ("a", "b"), "call", "rule"),
        Asking("ses_1", "request", "read", ("a", "b"), "call", ("*",)),
        AnswerRecorded("ses_1"),
    ],
)
def test_change_round_trip(change: Change) -> None:
    form = encode_change(change, 15)
    assert form["type"] == "change"
    assert form["sequence"] == 15
    assert isinstance(form["event"]["type"], str)
    assert decode_change(json.loads(json.dumps(form))) == (change, 15)


def test_the_change_has_an_explicit_wire_shape() -> None:
    assert encode_change(
        ToolRequested("ses_1", "req", "read", ("notes.txt",), "call", ("*.txt",)),
        12,
    ) == {
        "type": "change",
        "sequence": 12,
        "event": {
            "type": "tool_requested",
            "session": "ses_1",
            "request": "req",
            "action": "read",
            "resources": ["notes.txt"],
            "call": "call",
            "patterns": ["*.txt"],
        },
    }
    assert encode_change(Text("ses_1", "hi"), 13) == {
        "type": "change",
        "sequence": 13,
        "event": {"type": "text", "session": "ses_1", "delta": "hi"},
    }


def test_an_unknown_change_tag_is_not_read_as_a_failure() -> None:
    form = {
        "type": "change",
        "sequence": 4,
        "event": {"type": "not_a_change", "session": "ses_1", "message": "unknown"},
    }
    with pytest.raises(ValueError, match="Unknown Conversation change"):
        decode_change(json.loads(json.dumps(form)))

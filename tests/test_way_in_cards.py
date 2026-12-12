import json

from thoth.engine import Choice, FormAsked, FormField
from thoth.permissions import AdminRequest, Asking
from thoth.way_in import (
    decode_admin,
    decode_approval,
    decode_form,
    encode_admin,
    encode_approval,
    encode_form,
    encode_remote_admin,
)


def test_approval_card_round_trip() -> None:
    card = Asking(
        "ses_1", "req_1", "read", ("notes.txt", "other.txt"), "call_1", ("*.txt",)
    )
    form = encode_approval(card)
    assert form["type"] == "approval"
    assert decode_approval(json.loads(json.dumps(form))) == card


def test_an_approval_card_says_whether_always_allow_is_taken() -> None:
    card = Asking("ses_1", "req_1", "command", ("ls",), "call_1", always=False)
    assert decode_approval(json.loads(json.dumps(encode_approval(card)))) == card


def test_form_card_round_trip() -> None:
    card = FormAsked(
        "ses_1",
        "form_1",
        (
            FormField(
                "colour",
                "Colour",
                "Which colour?",
                (Choice("red", "Red", "Warm"), Choice("blue", "Blue")),
                True,
                True,
            ),
        ),
    )
    form = encode_form(card)
    assert form["type"] == "form"
    assert decode_form(json.loads(json.dumps(form))) == card


def test_admin_card_round_trip() -> None:
    card = AdminRequest(("test", "one"), "user", True, expires_at=398.0)
    form = encode_admin(card)
    assert form["type"] == "admin"
    assert form["expires_at"] == 398.0
    assert decode_admin(json.loads(json.dumps(form))) == card


def test_remote_admin_has_only_a_message_and_minutes_left() -> None:
    card = AdminRequest(("test", "one"), expires_at=398.0)
    form = json.loads(json.dumps(encode_remote_admin(card, 159.0)))
    assert form == {
        "type": "approve_on_box",
        "message": "Approve on the box",
        "minutes_left": 4,
    }
    assert encode_remote_admin(card, 399.0)["minutes_left"] == 0
    assert encode_remote_admin(AdminRequest(()), 159.0)["minutes_left"] == 0


def test_waiting_cards_survive_in_a_conversation_snapshot() -> None:
    from thoth.activity import Step
    from thoth.conversations import Conversation
    from thoth.way_in import decode_conversation, encode_conversation

    conversation = Conversation(session="ses_1")
    turn = conversation.asked("Read notes")
    turn.admin = AdminRequest(("test",), expires_at=120.0)
    turn.asking = Asking("ses_1", "req_1", "read", ("notes.txt",), "call_1")
    turn.held = Step("read", ("notes.txt",), call="call_1")
    turn.queued = [
        (
            Asking("ses_1", "req_2", "read", ("other.txt",), "call_2"),
            Step("read", ("other.txt",), call="call_2"),
        )
    ]
    turn.form = FormAsked("ses_1", "form_1", (FormField("name", "Name", "Which?"),))
    restored, _ = decode_conversation(
        json.loads(json.dumps(encode_conversation(conversation, 10)))
    )
    assert restored.turns == conversation.turns

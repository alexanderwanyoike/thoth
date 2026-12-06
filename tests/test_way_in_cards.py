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

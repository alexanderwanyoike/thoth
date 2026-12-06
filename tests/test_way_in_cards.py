import json

from thoth.engine import Choice, FormAsked, FormField
from thoth.permissions import Asking
from thoth.way_in import decode_approval, decode_form, encode_approval, encode_form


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

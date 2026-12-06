import json

from thoth.permissions import Asking
from thoth.way_in import decode_approval, encode_approval


def test_approval_card_round_trip() -> None:
    card = Asking(
        "ses_1", "req_1", "read", ("notes.txt", "other.txt"), "call_1", ("*.txt",)
    )
    form = encode_approval(card)
    assert form["type"] == "approval"
    assert decode_approval(json.loads(json.dumps(form))) == card

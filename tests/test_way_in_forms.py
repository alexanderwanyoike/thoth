import json

from thoth.activity import Step
from thoth.way_in import decode_step, encode_step


def test_step_survives_a_json_round_trip() -> None:
    step = Step(
        "read",
        ("file", "other"),
        allowed=False,
        call="call_1",
        input={"paths": ["file", "other"], "options": {"limit": 5}},
        output="contents",
        error="not found",
        exit=1,
        refused_by="rule",
    )

    form = encode_step(step)
    assert form["type"] == "step"
    assert decode_step(json.loads(json.dumps(form))) == step
    minimal = Step("read", ())
    assert decode_step(json.loads(json.dumps(encode_step(minimal)))) == minimal

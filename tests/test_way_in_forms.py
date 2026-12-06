import json

import pytest

from thoth.activity import Step
from thoth.conversations import State, Turn
from thoth.engine import ModelRef
from thoth.log import Change
from thoth.proposals import Proposal
from thoth.tasks import Progress, Task
from thoth.way_in import decode_step, decode_turn, encode_step, encode_turn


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


@pytest.mark.parametrize("state", [State.ANSWERING, State.DONE, State.FAILED])
def test_turn_survives_a_json_round_trip(state: State) -> None:
    turn = Turn(
        question="question",
        answer="answer",
        state=state,
        model=ModelRef("provider", "model"),
        steps=[Step("read", ("notes.txt",))],
        doing="Reading",
        error="not found" if state is State.FAILED else "",
        changes=[
            Change(
                "saved",
                {"action": "revert_commit", "name": "test", "commit": "abc"},
                "test",
            )
        ],
        served=2,
        proposals=[Proposal("a-skill", "description", "body")],
        held=Step("write", ("notes.txt",)),
        tasks=[Task("Read notes", Progress.DONE)],
        message="message_1",
        note="notice",
        finished=None if state is State.ANSWERING else 100.5,
    )
    form = encode_turn(turn)
    assert form["type"] == "turn"
    assert decode_turn(json.loads(json.dumps(form))) == turn

    waiting = Turn("Question still waiting")
    assert decode_turn(json.loads(json.dumps(encode_turn(waiting)))) == waiting

import json
from pathlib import Path

import pytest

from tests.opencode_call import opencode_call
from thoth.activity import Step
from thoth.conversations import Conversation, State, Turn
from thoth.engine import Abilities, ActionFields, ModelRef, Past, PlanUsed
from thoth.log import Change
from thoth.proposals import Proposal
from thoth.status import Status
from thoth.tasks import Progress, Task
from thoth.way_in import (
    decode_conversation,
    decode_history,
    decode_step,
    decode_turn,
    encode_conversation,
    encode_history,
    encode_step,
    encode_turn,
)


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
        fields=ActionFields(
            command="ls",
            path="/a",
            old_text="x",
            new_text="y",
            tasks=(Task("Edit a.txt", Progress.UNDER_WAY),),
        ),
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


def test_conversation_snapshot_survives_a_json_round_trip() -> None:
    conversation = Conversation(session="ses_1", folder=Path("/home/test/project"))
    conversation.asked("first").end(State.DONE)
    conversation.asked("second").end(State.FAILED)
    conversation.asked("third").move(State.ANSWERING)
    conversation.model = ModelRef("provider", "model")
    conversation.tokens_spent = 512
    conversation.engine = "claude"
    conversation.queued("message_4", "fourth")
    conversation.abilities = Abilities(go_back=False, take_back=False)

    form = encode_conversation(conversation, 17)
    assert form["type"] == "conversation"
    assert form["sequence"] == 17
    restored, sequence = decode_conversation(json.loads(json.dumps(form)))
    assert sequence == 17
    assert restored.session == conversation.session
    assert restored.folder == conversation.folder
    assert restored.turns == conversation.turns
    assert restored.model == conversation.model
    assert restored.engine == "claude"
    assert restored.tokens_spent == conversation.tokens_spent
    assert restored.waiting == conversation.waiting
    assert restored.abilities == conversation.abilities
    assert restored.busy
    assert encode_conversation(restored, sequence) == form

    draft = encode_conversation(Conversation(), 0)
    assert (
        encode_conversation(*decode_conversation(json.loads(json.dumps(draft))))
        == draft
    )


@pytest.mark.parametrize("status", [Status.WORKING, Status.WAITING, Status.DONE, None])
def test_history_entry_survives_a_json_round_trip(status: Status | None) -> None:
    past = Past(
        "ses_1", "First Conversation", Path("/home/test/project"), 100.5, "claude"
    )
    form = encode_history(past, status)
    assert form["type"] == "history_entry"
    assert decode_history(json.loads(json.dumps(form))) == (past, status)


def test_a_conversation_without_an_engine_is_an_opencode_conversation() -> None:
    """Every Conversation before Claude and Gemini was on opencode."""
    past = Past("ses_1", "First Conversation", Path("/home/test/project"), 100.5)
    assert (past.engine, Conversation().engine) == ("opencode", "opencode")


def _replayed(talk: Conversation, then: object) -> tuple[Conversation, Conversation]:
    """``talk`` on the service and as a Screen decodes it, after ``then``."""
    copy, _ = decode_conversation(json.loads(json.dumps(encode_conversation(talk, 1))))
    talk.apply(then)
    copy.apply(then)
    return talk, copy


def test_a_paragraph_break_still_comes_after_a_decoded_conversation() -> None:
    from thoth.engine import Answered, Text, Tokens

    talk = Conversation(session="ses_1")
    talk.asked("question")
    talk.apply(Text("ses_1", "first"))
    talk.apply(Answered("ses_1", ModelRef("p", "m"), Tokens(1, 1, 0, 0, 0), 0.0))
    service, screen = _replayed(talk, Text("ses_1", "second"))
    assert screen.turns[-1].answer == service.turns[-1].answer


def test_a_refused_call_keeps_its_input_after_a_decoded_conversation() -> None:
    from thoth.permissions import Refused

    talk = Conversation(session="ses_1")
    talk.asked("question")
    talk.apply(opencode_call("ses_1", "call_1", {"command": "rm -rf build"}, False))
    service, screen = _replayed(talk, Refused("ses_1", "command", ("rm",), "call_1"))
    assert screen.turns[-1].steps[-1].input == {"command": "rm -rf build"}
    assert screen.turns[-1].steps == service.turns[-1].steps


def test_a_model_keeps_its_engine_through_the_way_in() -> None:
    from thoth.way_in.model import decode_model, encode_model

    on_claude = ModelRef("anthropic", "claude-opus-5-5", "claude")
    form = json.loads(json.dumps(encode_model(on_claude)))
    assert (decode_model(form), ModelRef("p", "m").engine) == (on_claude, "opencode")


def test_a_conversations_plan_limits_cross_the_way_in() -> None:
    talk = Conversation(session="ses_1")
    talk.asked("count to sixty")
    talk.apply(PlanUsed("ses_1", "five_hour", 0.9, 1700000000.0))
    copy, _ = decode_conversation(json.loads(json.dumps(encode_conversation(talk, 1))))
    assert copy.plan == talk.plan

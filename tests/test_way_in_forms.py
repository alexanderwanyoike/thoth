import json
from pathlib import Path

import pytest

from tests.opencode_call import opencode_call
from thoth.activity import Step
from thoth.conversations import Conversation, State, Turn
from thoth.engine import ActionFields, Attachment, ModelRef, Past, Progress, Task
from thoth.log import Change
from thoth.proposals import Proposal
from thoth.status import Status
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


@pytest.mark.parametrize("given", [{}, {"body": 12}])
def test_a_step_cannot_reference_a_missing_or_non_text_input(given) -> None:
    form = encode_step(Step("edit", (), input=given))
    form["fields"]["new_text"] = {"input": "body"}
    with pytest.raises(ValueError, match="missing or non-text input"):
        decode_step(form)


@pytest.mark.parametrize("state", [State.ANSWERING, State.DONE, State.FAILED])
def test_turn_survives_a_json_round_trip(state: State) -> None:
    turn = Turn(
        question="question",
        answer="answer",
        state=state,
        model=ModelRef("provider", "model"),
        steps=[
            Step("read", ("notes.txt",)),
            Step(
                "read",
                ("shot.png",),
                call="call_1",
                pictures=(
                    Attachment(
                        "call_1-0", "image/png", "shot.png", Path("/kept/call_1-0"), 3
                    ),
                ),
            ),
        ],
        doing="Reading",
        error="not found" if state is State.FAILED else "",
        changes=[
            Change(
                "saved",
                {"action": "revert_commit", "name": "test", "commit": "abc"},
                "test",
            ),
            Change(
                "Made Misty Forest",
                {"action": "delete_theme", "name": "misty-forest"},
                picture="/home/test/Pictures/Osiris/misty-forest.png",
            ),
        ],
        served=2,
        proposals=[Proposal("a-skill", "description", "body")],
        held=Step("write", ("notes.txt",)),
        tasks=[Task("Read notes", Progress.DONE)],
        message="message_1",
        note="notice",
        finished=None if state is State.ANSWERING else 100.5,
        attachments=(
            Attachment("a1", "image/png", "shot.png", Path("/kept/ses_1/a1"), 4),
        ),
        shown=(Attachment("call_9-0", "image/png", "map.png", Path("/kept/m"), 3),),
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
    conversation.queued("message_4", "fourth")

    form = encode_conversation(conversation, 17)
    assert form["type"] == "conversation"
    assert form["sequence"] == 17
    restored, sequence = decode_conversation(json.loads(json.dumps(form)))
    assert sequence == 17
    assert restored.session == conversation.session
    assert restored.folder == conversation.folder
    assert restored.turns == conversation.turns
    assert restored.model == conversation.model
    assert restored.tokens_spent == conversation.tokens_spent
    assert restored.waiting == conversation.waiting
    assert restored.busy
    assert encode_conversation(restored, sequence) == form

    draft = encode_conversation(Conversation(), 0)
    assert (
        encode_conversation(*decode_conversation(json.loads(json.dumps(draft))))
        == draft
    )


@pytest.mark.parametrize("status", [Status.WORKING, Status.WAITING, Status.DONE, None])
@pytest.mark.parametrize(
    "model",
    [ModelRef("openai", "gpt-5"), ModelRef("openai", "gpt-6.2-sol", "high"), None],
)
def test_history_entry_survives_a_json_round_trip(
    status: Status | None, model: ModelRef | None
) -> None:
    past = Past("ses_1", "First Conversation", Path("/home/test/project"), 100.5, model)
    form = encode_history(past, status)
    assert form["type"] == "history_entry"
    assert decode_history(json.loads(json.dumps(form))) == (past, status)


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


@pytest.mark.parametrize("finish_first", [False, True])
def test_a_fast_tool_keeps_its_edit_on_visible_and_queued_approvals(
    finish_first: bool,
) -> None:
    from thoth.engine import Action, ToolFinished
    from thoth.permissions import Allowed, Asking, Refused

    talk = Conversation(session="ses_1")
    talk.asked("Update the notes")
    for path in ("a.txt", "b.txt"):
        given = {"filePath": path, "content": f"New contents of {path}"}
        talk.apply(opencode_call("ses_1", path, given, False, Action.EDIT))
        talk.apply(Asking("ses_1", f"ask-{path}", Action.EDIT, (path,), path))
        if finish_first:
            talk.apply(ToolFinished("ses_1", path, ""))

    screen, _ = decode_conversation(
        json.loads(json.dumps(encode_conversation(talk, 1)))
    )
    for path, decision in (("a.txt", Allowed), ("b.txt", Refused)):
        screen.apply(decision("ses_1", Action.EDIT, (path,), path))
        if not finish_first:
            screen.apply(ToolFinished("ses_1", path, ""))
        step = screen.turns[-1].steps[-1]
        assert step.input == {"filePath": path, "content": f"New contents of {path}"}
        assert step.fields.new_text == f"New contents of {path}"


@pytest.mark.parametrize("finished", [False, True])
def test_stopping_leaves_one_copy_of_each_pending_child_edit(finished: bool) -> None:
    from thoth.engine import Action, Stopped, ToolFinished
    from thoth.permissions import Allowed, Asking, Refused

    talk = Conversation(session="ses_1")
    talk.asked("Update the notes")
    for call in ("parent", "first", "second"):
        given = {"filePath": call, "content": f"Updated notes by {call}"}
        talk.apply(opencode_call("ses_1", call, given, False, Action.EDIT))
        talk.apply(
            Asking("ses_1", call, Action.EDIT, (call,), call, child=call != "parent")
        )
        if finished:
            talk.apply(ToolFinished("ses_1", call, ""))
    talk.apply(Stopped("ses_1"))
    talk.asked("Continue")

    snapshot = json.dumps(encode_conversation(talk, 1))
    assert "Updated notes by parent" not in snapshot
    assert snapshot.count("Updated notes by first") == 1
    assert snapshot.count("Updated notes by second") == 1
    screen, _ = decode_conversation(json.loads(snapshot))
    screen.apply(Refused("ses_1", Action.EDIT, ("second.txt",), "second", "Rule"))
    screen.apply(Allowed("ses_1", Action.EDIT, ("first.txt",), "first"))
    turn = screen.turns[-1]
    assert not turn.waits_for_person
    refused, allowed = turn.steps
    assert refused.fields.new_text == "Updated notes by second"
    assert refused.resources == ("second.txt",)
    assert not refused.allowed
    assert refused.refused_by == "Rule"
    assert allowed.fields.new_text == "Updated notes by first"
    assert allowed.resources == ("first.txt",)


@pytest.mark.parametrize("approved", [False, True])
def test_a_screen_can_reopen_a_long_conversation_of_file_writes(approved: bool) -> None:
    from thoth.engine import Action, Finished, ToolFinished
    from thoth.permissions import Allowed, Asking
    from thoth.way_in.rpc_client import MAX_REPLY
    from thoth.way_in.rpc_message import line_of, notification

    talk = Conversation(session="ses_1")
    for turn in range(40):
        talk.asked("Update three files")
        for file in range(3):
            call = f"{turn}-{file}"
            path = f"{file}.txt"
            given = {"filePath": path, "content": "x" * (36 * 1024)}
            talk.apply(opencode_call("ses_1", call, given, False, Action.EDIT))
            if approved:
                talk.apply(Asking("ses_1", call, Action.EDIT, (path,), call))
                talk.apply(Allowed("ses_1", Action.EDIT, (path,), call))
            talk.apply(ToolFinished("ses_1", call, "Written"))
        talk.apply(Finished("ses_1"))

    params = {"type": "conversation_snapshot", "snapshot": encode_conversation(talk, 1)}
    line = line_of(notification("Snapshot", params))
    size = len(line)
    assert size <= MAX_REPLY
    restored, _ = decode_conversation(json.loads(line)["params"]["snapshot"])
    assert restored.turns == talk.turns


def test_a_picture_form_of_the_wrong_types_is_left_out_of_its_turn() -> None:
    """#188's Tech Debt: such a form was decoded, and the window would draw
    it."""
    from thoth.way_in.turn import decode_turn, encode_turn

    good = Attachment("a1", "image/png", "shot.png", Path("/kept/a1"), 4)
    turn = Turn("what is this?", "", State.DONE)
    turn.attachments = (good,)
    form = json.loads(json.dumps(encode_turn(turn)))
    form["attachments"] += [
        {"id": 7, "mime": "image/png", "name": "x", "path": "/kept/x", "size": 1},
        {"id": "a2", "mime": ["image/png"], "name": "x", "path": "/k", "size": 1},
        {"id": "a3", "mime": "image/png", "name": "x", "path": "/k", "size": True},
        {"id": "a4", "mime": "image/png", "name": "x"},
    ]

    assert decode_turn(form).attachments == (good,)


def test_picture_forms_that_are_not_a_list_of_forms_give_no_pictures() -> None:
    from thoth.way_in.attachment import attachments_in

    assert attachments_in(None) == ()
    assert attachments_in(["not a form"]) == ()


def test_a_change_form_from_an_older_service_or_with_an_odd_picture_has_none() -> None:
    """Review of #199: written after the code. An older service sends no
    picture, and a picture that is not text is left out."""
    from typing import cast

    from thoth.way_in.recorded_change import RecordedChangeForm, decode_recorded_change

    older = {
        "type": "recorded_change",
        "summary": "Made x",
        "undo": None,
        "program": None,
    }
    odd = {**older, "picture": 7}

    assert decode_recorded_change(cast(RecordedChangeForm, older)) == Change(
        "Made x", None
    )
    assert decode_recorded_change(cast(RecordedChangeForm, odd)) == Change(
        "Made x", None
    )

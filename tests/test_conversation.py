"""What the bar shows: questions, streamed answers, and who answered."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.opencode_call import opencode_call
from thoth.activity import Step
from thoth.conversations import Conversation, State, Turn
from thoth.engine import (
    Action,
    ActionFields,
    Answered,
    Attachment,
    Choice,
    Delivered,
    Event,
    Failed,
    Finished,
    FormAsked,
    FormField,
    ModelRef,
    PastTurn,
    Progress,
    Stopped,
    Task,
    Text,
    Tokens,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.log import Change
from thoth.permissions import AdminRequest, Allowed, Asking, Refused

S = "ses_1"
GPT = ModelRef("openai", "gpt-5.5")
MOOD = FormAsked(
    S,
    "frm_1",
    (FormField("q0", "Mood", "Which dusk?", (Choice("Deep dusk", "Deep dusk"),)),),
)


def tokens(input: int, output: int, reasoning: int = 0) -> Tokens:
    return Tokens(input, output, reasoning, cache_read=0, cache_write=0)


def test_a_question_waits_until_the_answer_starts() -> None:
    talk = Conversation()
    turn = talk.asked("hello")
    assert turn.question == "hello"
    assert turn.state is State.WAITING
    assert talk.busy


def test_the_answer_streams_into_the_latest_turn() -> None:
    talk = Conversation()
    talk.asked("hello")
    talk.apply(Text(S, "hi "))
    talk.apply(Text(S, "there"))
    assert talk.turns[-1].answer == "hi there"
    assert talk.turns[-1].state is State.ANSWERING


@pytest.mark.parametrize("ending", ["", "\n", "\n\n"])
def test_text_after_a_complete_step_starts_a_new_paragraph(ending: str) -> None:
    talk = Conversation()
    talk.asked("make a timer")
    talk.apply(Text(S, f"Wired up the controls.{ending}"))
    talk.apply(Answered(S, GPT, tokens(10, 2), cost=0.0))
    talk.apply(Text(S, "Built your app."))
    assert talk.turns[-1].answer == "Wired up the controls.\n\nBuilt your app."


def test_a_finished_answer_names_its_model_and_frees_the_bar() -> None:
    talk = Conversation()
    talk.asked("hello")
    talk.apply(Text(S, "hi"))
    talk.apply(Answered(S, GPT, tokens(10, 2), cost=0.0))
    talk.apply(Finished(S))
    turn = talk.turns[-1]
    assert turn.state is State.DONE
    assert turn.model == GPT
    assert not talk.busy


def test_the_model_in_play_is_the_last_one_that_answered() -> None:
    talk = Conversation()
    assert talk.model is None
    talk.asked("hello")
    talk.apply(Answered(S, GPT, tokens(1, 1), cost=0.0))
    assert talk.model == GPT


def test_tokens_spent_add_up_across_the_conversation() -> None:
    talk = Conversation()
    talk.asked("one")
    talk.apply(Answered(S, GPT, tokens(10, 2, 3), cost=0.0))
    talk.apply(Finished(S))
    talk.asked("two")
    talk.apply(Answered(S, GPT, tokens(20, 4), cost=0.0))
    assert talk.tokens_spent == 39


def test_a_refused_action_is_shown_on_its_turn() -> None:
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(opencode_call(S, "call_1", {"command": "ls /etc"}, executed=False))
    talk.apply(Refused(S, Action.COMMAND, ("ls /etc",)))
    assert talk.turns[-1].steps == [Step(Action.COMMAND, ("ls /etc",), allowed=False)]


@pytest.mark.parametrize(
    ("name", "given", "action", "resources"),
    [
        ("read", {"path": "/etc/hostname"}, "read", ("/etc/hostname",)),
        ("edit", {"filePath": "main.py"}, "edit", ("main.py",)),
        (Action.COMMAND, {"command": "uname -r"}, Action.COMMAND, ("uname -r",)),
        (Action.SEARCH_WEB, {"query": "gtk 4"}, Action.SEARCH_WEB, ("gtk 4",)),
        ("subagent", {"agent": "reviewer", "prompt": "x"}, "subagent", ("reviewer",)),
        (
            "edit",
            {"patchText": "*** Begin Patch\n*** Update File: /c/main.py\n+x"},
            "edit",
            ("/c/main.py",),
        ),
    ],
)
def test_a_tool_the_engine_ran_without_asking_is_a_step(
    name: str, given: dict[str, object], action: str, resources: tuple[str, ...]
) -> None:
    """The Engine's rules allowed it, so no decision of the Harness's names it
    (ADR 0020); it is shown as the action it is."""
    talk = Conversation()
    talk.asked("go on")
    called = opencode_call(S, "c1", given, False, name)
    talk.apply(called)
    assert talk.turns[-1].steps == [
        Step(action, resources, True, "c1", given, fields=called.fields)
    ]


@pytest.mark.parametrize(
    ("fields", "resources"),
    [
        (ActionFields(path="/etc/hostname"), ("/etc/hostname",)),
        (ActionFields(command="uname -r"), ("uname -r",)),
        (ActionFields(path="src", pattern="TODO"), ("src",)),
        (ActionFields(agent="reviewer"), ("reviewer",)),
        (
            ActionFields(patch="*** Begin Patch\n*** Update File: /c/main.py\n+x"),
            ("/c/main.py",),
        ),
        (ActionFields(), ()),
    ],
)
def test_a_step_the_engine_ran_names_its_subject_from_the_osiris_fields(
    fields: ActionFields, resources: tuple[str, ...]
) -> None:
    talk = Conversation()
    talk.asked("go on")
    talk.apply(ToolCalled(S, "c1", {}, False, "read", fields))
    assert talk.turns[-1].steps[0].resources == resources


def test_a_tool_that_then_asks_is_held_and_shown_once_answered() -> None:
    """The call is reported before the Engine asks about it."""
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(opencode_call(S, "c1", {"command": "ls /etc"}, False, Action.COMMAND))
    talk.apply(Asking(S, "per_1", Action.COMMAND, ("ls /etc",), "c1"))
    assert talk.turns[-1].steps == []
    assert talk.turns[-1].held is not None
    talk.apply(Allowed(S, Action.COMMAND, ("ls /etc",), "c1"))
    assert [step.call for step in talk.turns[-1].steps] == ["c1"]


def test_while_a_card_waits_the_answer_says_it_waits_for_the_person() -> None:
    """Not that it runs the action: nothing runs until the person answers."""
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(opencode_call(S, "c1", {"command": "ls /etc"}, False, Action.COMMAND))
    talk.apply(Asking(S, "per_1", Action.COMMAND, ("ls /etc",), "c1"))
    assert talk.turns[-1].doing == "Waiting for you"


def test_what_auto_mode_allows_is_shown_once() -> None:
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(opencode_call(S, "c1", {"command": "ls /etc"}, False, Action.COMMAND))
    talk.apply(Allowed(S, Action.COMMAND, ("ls /etc",), "c1"))
    assert [step.call for step in talk.turns[-1].steps] == ["c1"]


def test_the_catalogues_code_is_not_read_for_steps() -> None:
    """What it runs comes from the tool server (#183): code written another way
    would hide a step."""
    talk = Conversation()
    talk.asked("make it calm")
    code = "await tools.osiris.create_theme(i); await tools.osiris.apply_theme(t)"
    talk.apply(opencode_call(S, "c1", {"code": code}, False, "execute"))
    assert talk.turns[-1].steps == []


def test_each_tool_the_server_ran_is_a_step_once() -> None:
    talk = Conversation()
    talk.asked("make it calm")
    talk.ran(["osiris_create_theme"])
    talk.ran(["osiris_create_theme", "osiris_apply_theme"])
    assert [step.action for step in talk.turns[-1].steps] == [
        "osiris_create_theme",
        "osiris_apply_theme",
    ]


def todos(*items: tuple[str, str]) -> dict[str, object]:
    return {"todos": [{"content": c, "status": s} for c, s in items]}


def test_the_engines_task_list_is_kept_on_its_turn_as_it_changes() -> None:
    """As opencode 2.2.4 does: each todowrite call carries the whole list."""
    talk = Conversation()
    talk.asked("make two files")
    first = todos(("Create c.txt", "in_progress"), ("Edit a.txt", "pending"))
    talk.apply(opencode_call(S, "c1", first, False, Action.TASKS))
    later = todos(("Create c.txt", "completed"), ("Edit a.txt", "in_progress"))
    talk.apply(opencode_call(S, "c2", later, False, Action.TASKS))
    turn = talk.turns[-1]
    assert turn.tasks == [
        Task("Create c.txt", Progress.DONE),
        Task("Edit a.txt", Progress.UNDER_WAY),
    ]
    assert turn.steps == []


def test_the_task_list_comes_from_the_osiris_fields() -> None:
    talk = Conversation()
    talk.asked("make two files")
    tasks = (Task("Create c.txt", Progress.UNDER_WAY),)
    talk.apply(ToolCalled(S, "c1", {}, False, Action.TASKS, ActionFields(tasks=tasks)))
    assert talk.turns[-1].tasks == list(tasks)


def test_a_step_carries_the_osiris_fields_of_its_tool_call() -> None:
    fields = ActionFields(command="ls /etc")
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(ToolCalled(S, "c1", {}, False, fields=fields))
    talk.apply(Asking(S, "per_1", Action.COMMAND, ("ls /etc",), "c1"))
    assert talk.turns[-1].held is not None
    assert talk.turns[-1].held.fields == fields
    talk.apply(Allowed(S, Action.COMMAND, ("ls /etc",), "c1"))
    talk.apply(ToolCalled(S, "c2", {}, False, Action.READ, ActionFields(path="/a")))
    talk.apply(ToolCalled(S, "c3", {}, False, fields=ActionFields(command="rm x")))
    talk.apply(Refused(S, Action.COMMAND, ("rm x",), "c3"))
    assert [step.fields for step in talk.turns[-1].steps] == [
        fields,
        ActionFields(path="/a"),
        ActionFields(command="rm x"),
    ]


def test_a_step_carries_the_input_of_its_tool_call() -> None:
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(opencode_call(S, "call_1", {"command": "ls /etc"}, executed=False))
    talk.apply(Allowed(S, Action.COMMAND, ("ls /etc",), "call_1"))
    assert talk.turns[-1].steps[0].input == {"command": "ls /etc"}


def test_a_step_carries_what_its_tool_call_gave_back() -> None:
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(Allowed(S, Action.COMMAND, ("ls /etc",), "call_1"))
    talk.apply(ToolFinished(S, "call_1", "NetworkManager\nUPower\n", exit=0))
    step = talk.turns[-1].steps[0]
    assert (step.output, step.exit, step.error) == ("NetworkManager\nUPower\n", 0, "")


def test_a_step_carries_the_pictures_its_tool_gave_back() -> None:
    """Card 9: the turn draws them under the answer."""
    shown = Attachment("call_1-0", "image/png", "shot.png", Path("/kept/call_1-0"), 3)
    talk = Conversation()
    talk.asked("what is in shot.png?")
    talk.apply(Allowed(S, "read", ("shot.png",), "call_1"))
    talk.apply(ToolFinished(S, "call_1", "Image read successfully", shown=(shown,)))
    assert talk.turns[-1].steps[0].pictures == (shown,)


def test_pictures_from_a_call_with_no_step_go_on_its_turn() -> None:
    """Review of #200: opencode runs connector tools through its code tool,
    execute, which is no step; their pictures come back on it."""
    shown = Attachment("call_9-0", "image/png", "map.png", Path("/kept/call_9-0"), 3)
    talk = Conversation()
    talk.asked("show me the map")
    talk.apply(ToolCalled(S, "call_9", {"code": "..."}, True, "execute"))
    talk.apply(ToolFinished(S, "call_9", "done", shown=(shown,)))
    assert talk.turns[-1].shown == (shown,)


def test_a_step_whose_tool_failed_carries_why() -> None:
    talk = Conversation()
    talk.asked("read the notes")
    talk.apply(Allowed(S, "read", ("notes.txt",), "call_1"))
    talk.apply(ToolFinished(S, "call_1", "", error="File not found"))
    assert talk.turns[-1].steps[0].error == "File not found"


def test_a_refused_step_carries_the_rule_that_refused_it() -> None:
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(
        Refused(S, Action.COMMAND, ("ls /etc",), "call_1", "Runs only with X on")
    )
    assert talk.turns[-1].steps[0].refused_by == "Runs only with X on"


def test_an_action_held_for_the_person_waits_on_its_turn_until_answered() -> None:
    talk = Conversation()
    talk.asked("list /etc")
    asking = Asking(S, "per_1", Action.COMMAND, ("ls /etc",), "call_1")
    talk.apply(asking)
    assert talk.turns[-1].asking == asking
    talk.apply(Allowed(S, Action.COMMAND, ("ls /etc",), "call_1"))
    assert talk.turns[-1].asking is None


def test_two_actions_asked_at_once_each_get_their_card_in_turn() -> None:
    """The model may call two commands in parallel; the second waits behind
    the first and comes up when the first is answered (#229)."""
    talk = Conversation()
    talk.asked("set up the tests")
    first = Asking(S, "per_1", Action.COMMAND, ("command -v xvfb-run",), "call_1")
    second = Asking(S, "per_2", Action.COMMAND, ("git status --short",), "call_2")
    talk.apply(first)
    talk.apply(second)
    assert talk.turns[-1].asking == first
    talk.apply(Allowed(S, Action.COMMAND, ("command -v xvfb-run",), "call_1"))
    assert talk.turns[-1].asking == second


def test_an_action_held_for_the_person_shows_as_the_step_it_would_be() -> None:
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(opencode_call(S, "call_1", {"command": "ls -la /etc"}, executed=False))
    talk.apply(Asking(S, "per_1", Action.COMMAND, ("ls /etc",), "call_1"))
    held = talk.turns[-1].held
    assert held is not None
    assert (held.action, held.input) == (Action.COMMAND, {"command": "ls -la /etc"})


@pytest.mark.parametrize("first_card", ["held", "queued", "approved"])
def test_a_second_permission_shows_the_full_command(first_card: str) -> None:
    talk = Conversation()
    turn = talk.asked("Check the notes")
    if first_card == "queued":
        talk.apply(Asking(S, "other", Action.READ, ("a.txt",), "c2"))
    command = "ls -la /tmp/notes"
    talk.apply(opencode_call(S, "c1", {"command": command}, False, Action.COMMAND))
    talk.apply(Asking(S, "folder", Action.OUTSIDE_FOLDER, ("/tmp/notes",), "c1"))
    approved = Allowed(S, Action.OUTSIDE_FOLDER, ("/tmp/notes",), "c1")
    if first_card == "approved":
        talk.apply(approved)
    shell = Asking(S, "shell", Action.COMMAND, ("ls", "/tmp/notes"), "c1")
    talk.apply(shell)
    if first_card == "queued":
        talk.apply(Allowed(S, Action.READ, ("a.txt",), "c2"))
    if first_card != "approved":
        talk.apply(approved)

    assert turn.asking == shell
    assert turn.held is not None
    assert turn.held.input == {"command": command}
    assert turn.held.fields.command == command


def test_a_held_actions_card_goes_when_the_answer_ends() -> None:
    talk = Conversation()
    talk.asked("list /etc")
    talk.apply(Asking(S, "per_1", Action.COMMAND, ("ls /etc",), "call_1"))
    talk.apply(Stopped(S))
    assert (talk.turns[-1].asking, talk.turns[-1].held) == (None, None)


def test_a_card_asked_for_again_is_not_queued_behind_itself() -> None:
    """Cards are brought back from what the Engine still waits on, as when
    a Conversation is opened again; one already showing stays one card."""
    talk = Conversation()
    talk.asked("set up the tests")
    asking = Asking(S, "per_1", Action.COMMAND, ("command -v xvfb-run",), "call_1")
    talk.apply(asking)
    talk.apply(asking)
    talk.apply(Allowed(S, Action.COMMAND, ("command -v xvfb-run",), "call_1"))
    assert talk.turns[-1].asking is None


def test_queued_cards_go_when_the_answer_ends() -> None:
    talk = Conversation()
    talk.asked("set up the tests")
    talk.apply(Asking(S, "per_1", Action.COMMAND, ("command -v xvfb-run",), "call_1"))
    talk.apply(Asking(S, "per_2", Action.COMMAND, ("git status --short",), "call_2"))
    talk.apply(Stopped(S))
    talk.apply(Allowed(S, Action.COMMAND, ("command -v xvfb-run",), "call_1"))
    assert talk.turns[-1].asking is None


def test_an_allowed_action_is_not_shown_as_refused() -> None:
    talk = Conversation()
    talk.asked("make it calm")
    talk.apply(ToolRequested(S, "per_1", "osiris_apply_theme", ("*",)))
    talk.apply(Allowed(S, "osiris_apply_theme", ("*",)))
    assert all(step.allowed for step in talk.turns[-1].steps)


def test_every_decided_action_is_a_step_of_its_turn_in_order() -> None:
    talk = Conversation()
    talk.asked("add a pause button")
    talk.apply(Allowed(S, "read", ("main.py",)))
    talk.apply(Refused(S, Action.COMMAND, ("ls",)))
    talk.apply(Allowed(S, "edit", ("main.py",)))
    assert talk.turns[-1].steps == [
        Step("read", ("main.py",)),
        Step(Action.COMMAND, ("ls",), allowed=False),
        Step("edit", ("main.py",)),
    ]


def test_a_turn_is_thinking_until_a_step_then_doing_that_step() -> None:
    talk = Conversation()
    turn = talk.asked("add a pause button")
    assert turn.doing == "Thinking"
    talk.apply(Allowed(S, "edit", ("pomodoro/main.py",)))
    assert turn.doing == "Editing pomodoro/main.py"


def test_once_a_step_is_complete_the_turn_is_thinking_again() -> None:
    talk = Conversation()
    turn = talk.asked("add a pause button")
    talk.apply(Allowed(S, "edit", ("pomodoro/main.py",)))
    talk.apply(Answered(S, GPT, tokens(10, 2), cost=0.0))
    assert turn.doing == "Thinking"


def test_while_the_answer_streams_the_turn_is_writing() -> None:
    talk = Conversation()
    turn = talk.asked("hello")
    talk.apply(Text(S, "hi"))
    assert turn.doing == "Writing"


def test_a_refused_step_leaves_the_turn_thinking() -> None:
    talk = Conversation()
    turn = talk.asked("list /etc")
    talk.apply(Allowed(S, "read", ("main.py",)))
    talk.apply(Refused(S, Action.COMMAND, ("ls /etc",)))
    assert turn.doing == "Thinking"


def test_a_failure_keeps_the_engines_reason() -> None:
    talk = Conversation()
    talk.asked("hello")
    talk.apply(Failed(S, "No account is connected"))
    assert talk.turns[-1].state is State.FAILED
    assert talk.turns[-1].error == "No account is connected"
    assert not talk.busy


def test_a_stopped_answer_keeps_what_had_arrived() -> None:
    talk = Conversation()
    talk.asked("hello")
    talk.apply(Text(S, "partial"))
    talk.apply(Stopped(S))
    assert talk.turns[-1].state is State.STOPPED
    assert talk.turns[-1].answer == "partial"


def test_events_before_any_question_change_nothing() -> None:
    talk = Conversation()
    talk.apply(Text(S, "stray"))
    assert talk.turns == []


def test_before_any_answer_the_model_in_play_is_the_chosen_default() -> None:
    talk = Conversation()
    default = ModelRef("openai", "gpt-6.1-sol")
    assert talk.model_in_play(default) == default
    assert talk.model_in_play(None) is None


def test_once_a_model_answers_it_is_the_model_in_play() -> None:
    talk = Conversation()
    talk.asked("hello")
    talk.apply(Answered(S, GPT, tokens(1, 1), cost=0.0))
    assert talk.model_in_play(ModelRef("openai", "gpt-6.1-sol")) == GPT


def test_a_model_chosen_after_an_answer_is_the_model_in_play() -> None:
    """Review of PR 197: the next answer uses it, so the model button and the
    effort panel show it, not the last model that answered."""
    talk = Conversation()
    talk.asked("hello")
    talk.apply(Answered(S, GPT, tokens(1, 1), cost=0.0))
    chosen = ModelRef("openai", "gpt-6.1-sol", "low")
    talk.chose(chosen)
    assert talk.model_in_play(None) == chosen


def test_a_model_chosen_while_an_answer_runs_outlasts_its_later_steps() -> None:
    """Review of PR 197: a step that still names the old level does not
    take back a level the session is already switched to."""
    talk = Conversation()
    talk.asked("hello")
    talk.apply(Answered(S, GPT.at("low"), tokens(1, 1), cost=0.0))
    talk.chose(GPT.at("high"))
    talk.apply(Answered(S, GPT.at("low"), tokens(1, 1), cost=0.0))
    assert talk.model_in_play(None) == GPT.at("high")
    assert talk.turns[-1].model == GPT.at("low")


def test_a_choice_outlasts_a_steered_answer_a_waiting_message_goes_on_under() -> None:
    """Review of PR 197: the waiting message starts a new Turn while the
    run that was going goes on, so its old-model steps undid the choice."""
    talk = Conversation()
    talk.asked("hello")
    talk.apply(Answered(S, GPT.at("low"), tokens(1, 1), cost=0.0))
    talk.queued("msg_2", "and in blue")
    talk.chose(GPT.at("high"))
    talk.apply(Delivered(S, "msg_2"))
    talk.apply(Answered(S, GPT.at("low"), tokens(1, 1), cost=0.0))
    assert talk.model_in_play(None) == GPT.at("high")


def test_the_next_answer_names_the_model_in_play_again() -> None:
    talk = Conversation()
    talk.chose(ModelRef("openai", "gpt-6.1-sol", "low"))
    talk.asked("hello")
    talk.apply(Answered(S, GPT, tokens(1, 1), cost=0.0))
    assert talk.model_in_play(None) == GPT


MADE = Change("Made Harbour", {"action": "delete_theme", "name": "harbour"})
APPLIED = Change("Applied Harbour", {"action": "apply_theme", "name": "nord"})


def test_a_turn_keeps_the_changes_it_led_to() -> None:
    talk = Conversation()
    talk.asked("make it calm")
    talk.changed([MADE, APPLIED])
    assert talk.turns[-1].changes == [MADE, APPLIED]


def test_a_turn_knows_the_programs_it_changed_once_each_in_order() -> None:
    talk = Conversation()
    talk.asked("make a timer and a notes app")
    talk.changed(
        [
            Change("Made Pomodoro", None, program="pomodoro"),
            MADE,
            Change("Made Notes", None, program="notes"),
            Change("Pomodoro: Add a pause button", None, program="pomodoro"),
        ]
    )
    assert talk.turns[-1].programs == ["pomodoro", "notes"]


def test_a_new_conversation_has_no_title_yet() -> None:
    assert Conversation().title is None


def test_a_conversation_is_titled_by_its_first_question() -> None:
    talk = Conversation()
    talk.asked("Make me a calm theme\nfor working late")
    talk.asked("Now warmer")
    assert talk.title == "Make me a calm theme"


def test_a_long_first_question_is_shortened_for_the_title() -> None:
    talk = Conversation()
    talk.asked("Build me a small pomodoro timer app in Python with breaks and stats")
    assert talk.title == "Build me a small pomodoro timer app in Python…"


def test_a_past_conversation_comes_back_with_its_answers() -> None:
    talk = Conversation.restored(
        [PastTurn("make a timer", "Made it.", GPT), PastTurn("thanks", "", None)]
    )
    assert [(t.question, t.answer, t.state, t.model) for t in talk.turns] == [
        ("make a timer", "Made it.", State.DONE, GPT),
        ("thanks", "", State.DONE, None),
    ]
    assert talk.title == "make a timer"
    assert talk.model == GPT
    assert not talk.busy


def test_a_conversation_knows_every_program_it_has_touched() -> None:
    talk = Conversation()
    talk.asked("make a timer")
    talk.changed([Change("Made Pomodoro", None, program="pomodoro")])
    talk.asked("and a notes app")
    talk.changed(
        [
            Change("Made Notes", None, program="notes"),
            Change("Pomodoro: Add a pause button", None, program="pomodoro"),
        ]
    )
    assert talk.programs == ["pomodoro", "notes"]


def test_a_restored_conversation_shows_the_tokens_it_had_spent() -> None:
    talk = Conversation.restored(
        [PastTurn("make a timer", "Made it.", GPT)], tokens_spent=2048
    )
    assert talk.tokens_spent == 2048


def test_a_restored_answer_keeps_when_it_finished() -> None:
    talk = Conversation.restored(
        [PastTurn("make a timer", "Made it.", GPT, finished=1795284321.0)]
    )
    assert talk.turns[0].finished == 1795284321.0


def test_an_answer_that_ends_keeps_when_it_ended() -> None:
    turn = Turn("make a timer")
    turn.end(State.DONE, clock=lambda: 42.0)
    assert turn.finished == 42.0


MADE = Change(
    "Made Pomodoro", {"action": "trash_program", "name": "pomodoro"}, "pomodoro"
)
THEME = Change("Made Harbour", {"action": "delete_theme", "name": "harbour"})


def test_a_restored_conversation_keeps_what_each_answer_changed() -> None:
    """Its Program cards come back with it."""
    talk = Conversation.restored(
        [PastTurn("make a timer", "Made it.", GPT), PastTurn("a theme", "Done.", GPT)],
        changes=[[MADE], [THEME]],
    )
    assert [turn.changes for turn in talk.turns] == [[MADE], [THEME]]
    assert talk.turns[0].programs == ["pomodoro"]


def test_changes_are_matched_to_the_latest_answers_when_history_is_longer() -> None:
    """Answers from before the log began have no changes to give back."""
    talk = Conversation.restored(
        [PastTurn("hi", "Hello.", GPT), PastTurn("make a timer", "Made it.", GPT)],
        changes=[[MADE]],
    )
    assert [turn.changes for turn in talk.turns] == [[], [MADE]]


PACMAN = AdminRequest(("pacman", "-S", "cowsay"))


def test_an_admin_password_request_is_shown_under_the_answer_asking() -> None:
    talk = Conversation()
    talk.asked("install cowsay")
    talk.asked("and fortune")
    talk.needs_password(PACMAN)
    assert talk.turns[-1].admin == PACMAN
    assert talk.turns[0].admin is None


def test_an_answered_admin_password_request_goes_away() -> None:
    talk = Conversation()
    talk.asked("install cowsay")
    talk.needs_password(PACMAN)
    talk.password_answered()
    assert talk.turns[-1].admin is None


def test_a_conversation_with_no_question_shows_no_admin_request() -> None:
    talk = Conversation()
    talk.needs_password(PACMAN)
    assert talk.turns == []


def test_a_message_sent_while_busy_waits_until_it_reaches_thoth() -> None:
    talk = Conversation()
    first = talk.asked("count to sixty")
    talk.queued("msg_2", "stop at ten")
    assert [w.text for w in talk.waiting] == ["stop at ten"]
    talk.apply(Delivered(S, "msg_2"))
    assert talk.waiting == []
    assert talk.turns[-1].question == "stop at ten"
    assert first.state is State.DONE


def test_a_cut_in_that_stops_the_delivered_question_goes_on_with_it() -> None:
    """The Engine takes the message in, the stop meant for the first answer
    lands on the new one, and the Engine resumes it at once."""
    talk = Conversation()
    talk.asked("count to sixty")
    talk.apply(Text(S, "1, 2"))
    talk.queued("msg_2", "stop at ten")
    talk.apply(Delivered(S, "msg_2"))
    talk.apply(Stopped(S))

    talk.apply(Text(S, "Stopping at ten."))
    talk.apply(Finished(S))

    assert [turn.state for turn in talk.turns] == [State.DONE, State.DONE]


def test_a_reopened_conversation_still_running_goes_on() -> None:
    """Thoth was restarted while the Engine ran on."""
    talk = Conversation.restored([PastTurn("make a timer", "Making", GPT)])

    talk.apply(Text(S, " it."))
    assert talk.busy
    talk.apply(Finished(S))

    assert (talk.turns[-1].state, talk.turns[-1].answer) == (State.DONE, "Making it.")


@pytest.mark.parametrize(
    ("first", "then", "state"),
    [
        (Finished(S), Stopped(S), State.STOPPED),
        (Stopped(S), Finished(S), State.DONE),
        (Stopped(S), Failed(S, "rate limited"), State.FAILED),
    ],
)
def test_the_last_ending_for_one_answer_wins(
    first: Event, then: Event, state: State
) -> None:
    """A cut-in's stop can land before the Engine's own ending for the answer
    it resumes, which may finish or fail with nothing written between."""
    talk = Conversation()
    talk.asked("make it calm")
    talk.apply(first)

    talk.apply(then)

    assert talk.turns[-1].state is state


def test_a_failure_after_a_stop_is_told_and_closes_the_cards() -> None:
    talk = Conversation()
    turn = talk.asked("list /etc")
    talk.apply(Stopped(S))
    turn.form = FormAsked(S, "que_1", ())

    talk.apply(Failed(S, "rate limited"))

    assert (turn.error, turn.form) == ("rate limited", None)


def test_a_waiting_message_taken_back_gives_its_text_back() -> None:
    talk = Conversation()
    talk.asked("count to sixty")
    talk.queued("msg_2", "stop at ten")
    assert talk.unqueued("msg_2") == "stop at ten"
    assert talk.waiting == []


def test_a_conversation_with_a_card_open_waits_for_the_person() -> None:
    talk = Conversation()
    talk.asked("list /etc")
    assert not talk.waits_for_person
    talk.apply(Asking(S, "per_1", Action.COMMAND, ("ls /etc",), "call_1"))
    assert talk.waits_for_person
    talk.apply(Allowed(S, Action.COMMAND, ("ls /etc",), "call_1"))
    talk.needs_password(AdminRequest(("pacman", "-S", "cowsay")))
    assert talk.waits_for_person


def test_what_the_model_asks_waits_on_its_turn_for_the_person() -> None:
    talk = Conversation()
    talk.asked("make it look like lavender at dusk")
    talk.apply(MOOD)
    assert talk.turns[-1].form == MOOD
    assert talk.turns[-1].doing == "Waiting for you"
    assert talk.waits_for_person


def test_an_answered_form_leaves_the_turn_and_the_model_goes_on() -> None:
    talk = Conversation()
    talk.asked("make it look like lavender at dusk")
    talk.apply(MOOD)
    talk.form_answered()
    assert talk.turns[-1].form is None
    assert talk.turns[-1].doing == "Thinking"
    assert not talk.waits_for_person


def test_a_refused_answer_puts_the_form_back_and_says_why() -> None:
    """The form still waits at the Engine, so the person must answer again."""
    talk = Conversation()
    talk.asked("make it look like lavender at dusk")
    talk.apply(MOOD)
    talk.form_answered()
    talk.form_refused(MOOD, "HTTP 400: Expected string array for form field: q1")
    turn = talk.turns[-1]
    assert turn.form == MOOD
    assert turn.doing == "Waiting for you"
    assert turn.note == (
        "Your answer was not sent: HTTP 400: Expected string array for form field: q1"
    )


def test_an_answer_sent_again_clears_why_the_first_was_not() -> None:
    talk = Conversation()
    talk.asked("make it look like lavender at dusk")
    talk.apply(MOOD)
    talk.form_answered()
    talk.form_refused(MOOD, "HTTP 500: busy")
    talk.form_answered()
    assert talk.turns[-1].note == ""


def test_a_refusal_after_the_answer_ended_brings_no_form_back() -> None:
    """The Engine dropped the form with the answer; nothing waits on it."""
    talk = Conversation()
    talk.asked("make it look like lavender at dusk")
    talk.apply(MOOD)
    talk.form_answered()
    talk.apply(Failed(S, "The Engine stopped"))
    talk.form_refused(MOOD, "HTTP 0: connection refused")
    assert talk.turns[-1].form is None
    assert not talk.waits_for_person


def test_a_form_left_open_goes_when_the_answer_ends() -> None:
    """The Engine cancels it; answering it would only fail."""
    talk = Conversation()
    talk.asked("make it look like lavender at dusk")
    talk.apply(MOOD)
    talk.apply(Stopped(S))
    assert talk.turns[-1].form is None


def test_a_question_can_be_gone_back_to_once_nothing_is_answering() -> None:
    """Its message names it to the Engine, which refuses while it runs."""
    talk = Conversation.restored([PastTurn("make x.txt", "Made it.", None, "msg_1")])
    first = talk.turns[0]
    assert first.message == "msg_1"
    assert talk.can_go_back(first)
    talk.asked("make y.txt")
    assert not talk.can_go_back(first)
    assert not talk.can_go_back(talk.turns[-1])


def test_only_the_latest_answer_can_be_tried_again() -> None:
    """Trying an earlier one again would drop every answer after it unasked."""
    talk = Conversation.restored(
        [
            PastTurn("make x.txt", "Made it.", None, "msg_1"),
            PastTurn("make y.txt", "Made it.", None, "msg_2"),
        ]
    )
    first, latest = talk.turns
    assert not talk.can_try_again(first)
    assert talk.can_try_again(latest)


def test_a_turn_knows_the_program_commits_its_question_made() -> None:
    """What its changes are shown from: a theme or a new folder has no commit."""
    turn = Turn(
        "build a coin flip",
        "Made it.",
        State.DONE,
        changes=[
            Change("Made coin-flip", {"action": "trash_program", "name": "coin-flip"}),
            Change(
                "coin-flip: Add a flip",
                {"action": "revert_commit", "name": "coin-flip", "commit": "abc"},
                "coin-flip",
            ),
            Change("Made Ember", {"action": "delete_theme", "name": "ember"}),
        ],
    )
    assert turn.commits == [("coin-flip", "abc")]


def test_a_past_conversation_comes_back_with_the_skills_its_answers_proposed() -> None:
    from thoth.proposals import Proposal

    tidy = Proposal("tidy-imports", "Sort imports", "Run ruff.")
    talk = Conversation.restored(
        [PastTurn("tidy my imports", "Done.", GPT), PastTurn("thanks", "", GPT)],
        proposals=[[tidy], []],
    )
    assert [t.proposals for t in talk.turns] == [[tidy], []]


SHOT = Attachment("a1", "image/png", "shot.png", Path("/kept/a1"), 4)


def test_a_question_asked_with_pictures_carries_them() -> None:
    turn = Conversation().asked("what is this?", (SHOT,))
    assert turn.attachments == (SHOT,)


def test_a_restored_question_carries_the_pictures_sent_with_its_message() -> None:
    """Matched by message: the Engine's past turns know nothing of them."""
    talk = Conversation.restored(
        [
            PastTurn("hello", "hi", None, message="msg_1"),
            PastTurn("what is this?", "a cat", None, message="msg_2"),
        ],
        attachments={"msg_2": (SHOT,)},
    )
    assert [turn.attachments for turn in talk.turns] == [(), (SHOT,)]

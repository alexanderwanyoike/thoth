"""The logged Engine writes what Thoth sends and hears to the Thoth log, around
any Engine, so a new Engine is logged with no code of its own."""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest
from osiris.platform import FakeFileSystem

from tests.test_harness import GPT, HOME, NOON, TOKENS, FakeEngine
from thoth.conversations import LoggedEngine
from thoth.engine import (
    Action,
    Answered,
    Engine,
    EngineError,
    Event,
    Failed,
    Question,
    Reply,
    Stopped,
    Text,
    ToolCalled,
    ToolRequested,
)
from thoth.log import LOG_FILE, HarnessLog


def logged() -> tuple[LoggedEngine, FakeEngine, FakeFileSystem]:
    engine, files = FakeEngine(), FakeFileSystem()
    log = HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
    return LoggedEngine(engine, log, set()), engine, files


def entries(files: FakeFileSystem) -> list[dict[str, object]]:
    if not files.exists(HOME / LOG_FILE):
        return []
    return [json.loads(line) for line in files.read(HOME / LOG_FILE).splitlines()]


def test_a_question_sent_is_logged_with_the_time_and_passed_on() -> None:
    subject, engine, files = logged()

    message = subject.send("ses_1", Question("hello"))

    assert (message, engine.sent) == ("msg_1", [("ses_1", "hello")])
    assert entries(files) == [
        {
            "time": "2026-10-17T12:00:00+00:00",
            "kind": "sent",
            "session": "ses_1",
            "text": "hello",
        }
    ]


class Spy:
    """Answers any call with what it was asked."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def __getattr__(self, name: str) -> Callable[..., object]:
        def call(*args: object) -> object:
            self.calls.append((name, args))
            return (name, args)

        return call


def test_it_has_every_call_of_the_engine_port() -> None:
    port = {name for name in vars(Engine) if not name.startswith("_")}
    assert port <= set(dir(LoggedEngine))


#: Each call the logged Engine passes on unlogged, and whether it gives
#: something back.
PASSED_ON = [
    ("start", (GPT, HOME), True),
    ("revert", ("ses_1", "msg_1"), True),
    ("keep_revert", ("ses_1",), False),
    ("cancel_revert", ("ses_1",), False),
    ("stop", ("ses_1",), False),
    ("switch_model", ("ses_1", GPT), False),
    ("rename", ("ses_1", "Calm"), False),
    ("archive", ("ses_1",), False),
    ("where", ("ses_1",), True),
    ("move", ("ses_1", HOME), False),
    ("conversations", (), True),
    ("history", ("ses_1",), True),
    ("attach_tools", ("osiris", ["tool_server"], HOME), False),
    ("has_tools", ("osiris", HOME), True),
    ("action", ("osiris", "apply_theme"), True),
]


@pytest.mark.parametrize(("name", "args", "gives"), PASSED_ON)
def test_a_call_it_does_not_log_is_passed_on_as_it_is(
    name: str, args: tuple[object, ...], *, gives: bool
) -> None:
    spy, files = Spy(), FakeFileSystem()
    log = HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
    subject = LoggedEngine(spy, log, set())

    given = getattr(subject, name)(*args)

    assert spy.calls == [(name, args)]
    assert given == ((name, args) if gives else None)
    assert entries(files) == []


@pytest.mark.parametrize(
    ("event", "entry"),
    [
        (
            Answered("ses_1", GPT, TOKENS, cost=0.25),
            {
                "kind": "answered",
                "session": "ses_1",
                "provider": "openai",
                "model": "gpt-5.5",
                "tokens": {
                    "input": 10,
                    "output": 4,
                    "reasoning": 2,
                    "cache_read": 0,
                    "cache_write": 0,
                },
                "cost": 0.25,
            },
        ),
        (
            ToolCalled("ses_1", "call_1", {"query": "x"}, executed=True),
            {
                "kind": "tool",
                "session": "ses_1",
                "call": "call_1",
                "input": {"query": "x"},
                "executed": True,
            },
        ),
        (
            Failed("ses_1", "no account connected"),
            {"kind": "failed", "session": "ses_1", "message": "no account connected"},
        ),
        (Stopped("ses_1"), {"kind": "stopped", "session": "ses_1"}),
    ],
)
def test_an_event_of_a_session_it_sent_on_is_logged_and_passed_on(
    event: Event, entry: dict[str, object]
) -> None:
    subject, engine, files = logged()
    subject.send("ses_1", Question("hello"))
    engine.stream = [event]

    assert list(subject.events()) == [event]
    assert entries(files)[-1] == {"time": "2026-10-17T12:00:00+00:00", **entry}


def test_streamed_text_and_requests_are_passed_on_but_not_logged() -> None:
    """Text comes piece by piece, and the request is logged by the policy
    that answers it."""
    subject, engine, files = logged()
    subject.send("ses_1", Question("hello"))
    engine.stream = [
        Text("ses_1", "hel"),
        ToolRequested("ses_1", "per_1", Action.READ, ("main.py",)),
    ]

    assert list(subject.events()) == engine.stream
    assert [entry["kind"] for entry in entries(files)] == ["sent"]


def test_another_programs_sessions_are_passed_on_but_not_logged() -> None:
    """opencode's event stream carries every session on the service,
    including ones its own terminal app opened."""
    subject, engine, files = logged()
    engine.stream = [Answered("ses_tui", GPT, TOKENS, cost=0.0), Stopped("ses_tui")]

    assert list(subject.events()) == engine.stream
    assert entries(files) == []


def test_the_events_of_a_conversation_opened_again_are_logged() -> None:
    """Thoth may have closed while the service ran on, still answering."""
    subject, engine, files = logged()
    subject.history("ses_old")
    engine.stream = [Stopped("ses_old")]

    list(subject.events())

    assert [entry["kind"] for entry in entries(files)] == ["stopped"]


def test_a_cut_in_is_logged_once_the_engine_has_it() -> None:
    subject, engine, files = logged()

    subject.cut_in("ses_1")

    assert engine.cut == ["ses_1"]
    assert entries(files)[-1] == {
        "time": "2026-10-17T12:00:00+00:00",
        "kind": "cut-in",
        "session": "ses_1",
    }


def test_a_message_taken_back_is_logged_once_the_engine_has_it() -> None:
    subject, engine, files = logged()

    subject.withdraw("ses_1", "msg_2")

    assert engine.withdrawn == [("ses_1", "msg_2")]
    assert entries(files)[-1] == {
        "time": "2026-10-17T12:00:00+00:00",
        "kind": "withdrawn",
        "session": "ses_1",
        "message": "msg_2",
    }


def test_a_form_answer_the_engine_takes_is_logged() -> None:
    subject, engine, files = logged()

    subject.answer_form("ses_1", "frm_1", {"q0": "Deep dusk", "q1": ("Wallpaper",)})

    assert engine.forms_answered == [
        ("ses_1", "frm_1", {"q0": "Deep dusk", "q1": ("Wallpaper",)})
    ]
    assert entries(files)[-1] == {
        "time": "2026-10-17T12:00:00+00:00",
        "kind": "form-answered",
        "session": "ses_1",
        "form": "frm_1",
        "answers": {"q0": "Deep dusk", "q1": ["Wallpaper"]},
    }


def test_a_form_answer_the_engine_refuses_is_logged_and_still_raised() -> None:
    """The Harness says why to the person."""
    subject, engine, files = logged()
    engine.form_refused = EngineError(
        "HTTP 400: Expected string array for form field: q1"
    )

    with pytest.raises(EngineError):
        subject.answer_form("ses_1", "frm_1", {"q1": "Clock"})

    assert entries(files)[-1] == {
        "time": "2026-10-17T12:00:00+00:00",
        "kind": "form-answer-failed",
        "session": "ses_1",
        "form": "frm_1",
        "error": "HTTP 400: Expected string array for form field: q1",
    }


def test_a_reply_the_engine_refuses_is_logged_and_still_raised() -> None:
    """The Harness goes on with the Conversation."""
    subject, engine, files = logged()

    def busy(*_args: object) -> None:
        raise EngineError("HTTP 500: busy")

    engine.reply = busy

    with pytest.raises(EngineError):
        subject.reply("ses_1", "per_1", Reply.ONCE, "")

    assert entries(files)[-1] == {
        "time": "2026-10-17T12:00:00+00:00",
        "kind": "reply-failed",
        "session": "ses_1",
        "request": "per_1",
        "error": "HTTP 500: busy",
    }


def test_a_reply_the_engine_takes_is_left_to_whoever_decided_it() -> None:
    """The person's answer or Auto mode logs it, in its own words."""
    subject, engine, files = logged()

    subject.reply("ses_1", "per_1", Reply.ONCE, "")

    assert engine.replies == [("ses_1", "per_1", Reply.ONCE, "")]
    assert entries(files) == []


def test_deleting_erases_a_conversation_from_the_engine_and_the_log() -> None:
    """What it did stays done (CONTEXT.md)."""
    subject, engine, files = logged()
    subject.send("ses_1", Question("hello"))
    subject.send("ses_2", Question("something else"))

    subject.delete("ses_1")

    assert engine.deleted == ["ses_1"]
    assert [entry["session"] for entry in entries(files)] == ["ses_2"]


def test_a_deleted_conversation_stays_out_of_the_log() -> None:
    """The service may still report an answer it cut off."""
    subject, engine, files = logged()
    subject.send("ses_1", Question("hello"))
    subject.delete("ses_1")
    engine.stream = [Stopped("ses_1")]

    list(subject.events())

    assert entries(files) == []


@pytest.mark.parametrize(
    ("call", "args"), [("cut_in", ("ses_1",)), ("withdraw", ("ses_1", "msg_2"))]
)
def test_a_cut_in_or_message_taken_back_the_engine_refuses_is_not_logged(
    call: str, args: tuple[str, ...]
) -> None:
    subject, engine, files = logged()

    def busy(*_args: object) -> None:
        raise EngineError("HTTP 500: busy")

    setattr(engine, call, busy)

    with pytest.raises(EngineError):
        getattr(subject, call)(*args)

    assert entries(files) == []


@pytest.mark.parametrize(
    "refusal",
    [EngineError("HTTP 500: busy"), TimeoutError("the read timed out")],
)
def test_a_conversation_the_engine_fails_to_delete_is_still_logged(
    refusal: Exception,
) -> None:
    """The Engine can fail with more than an Engine error, as on a timeout."""
    subject, engine, files = logged()
    subject.send("ses_1", Question("hello"))

    def busy(*_args: object) -> None:
        raise refusal

    engine.delete = busy
    with pytest.raises(type(refusal)):
        subject.delete("ses_1")
    engine.stream = [Stopped("ses_1")]
    list(subject.events())

    assert [entry["kind"] for entry in entries(files)] == ["sent", "stopped"]

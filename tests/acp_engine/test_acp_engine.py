"""The ACP Engine, against a fake Agent CLI."""

from __future__ import annotations

import asyncio
import gc
import json
import queue
import sys
import threading
import warnings
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from osiris.platform import ChildProcess, SubprocessChildren

from thoth.context import ContextUse
from thoth.engine import (
    Action,
    Choice,
    Delivered,
    EngineError,
    Event,
    Failed,
    Finished,
    FormAsked,
    FormField,
    Past,
    PlanUsed,
    Reply,
    Stopped,
    Text,
    ToolCalled,
    ToolFinished,
    ToolRequested,
)
from thoth.engine.adapters.acp_engine import (
    AcpEngine,
    AgentCli,
    connect,
    engine as acp_engine_module,
    loop_thread,
    running_agent,
)

FAKE = Path(__file__).with_name("fake_agent.py")


class Log:
    """The Thoth log, as the Engine writes to it."""

    def __init__(self) -> None:
        self.entries: list[tuple[str, dict[str, object]]] = []

    def write(self, kind: str, **fields: object) -> None:
        self.entries.append((kind, fields))


@pytest.fixture
def log() -> Log:
    return Log()


@pytest.fixture
def engine(request: pytest.FixtureRequest, log: Log) -> Iterator[AcpEngine]:
    script: dict[str, Any] = getattr(request, "param", {})
    cli = AgentCli(
        "fake",
        (sys.executable, str(FAKE), json.dumps(script)),
        names={"Shell": Action.COMMAND},
        plan_limits="_claude/rateLimit",
    )
    connected = connect(cli, SubprocessChildren(), log)
    yield connected
    connected.close()


def reading(engine: AcpEngine) -> queue.Queue[Event]:
    """The Engine's events, read on their own thread as the Harness reads them."""
    seen: queue.Queue[Event] = queue.Queue()

    def read() -> None:
        for event in engine.events():
            seen.put(event)

    threading.Thread(target=read, daemon=True).start()
    return seen


def answer(engine: AcpEngine, session: str) -> list[Event]:
    """The events of one answer, up to its end."""
    seen = reading(engine)
    events: list[Event] = []
    while not events or not isinstance(events[-1], Finished | Stopped | Failed):
        events.append(seen.get(timeout=10))
    return [event for event in events if event.session == session]


@pytest.mark.parametrize("engine", [{"answer": ["Hello", " there"]}], indirect=True)
def test_a_question_gets_the_answer_text(engine: AcpEngine, tmp_path: Path) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "Hi")
    assert answer(engine, session) == [
        Text(session, "Hello"),
        Text(session, " there"),
        Finished(session),
    ]


@pytest.mark.parametrize(
    "engine",
    [
        {
            "answer": [
                {
                    "id": "call-1",
                    "name": "Shell",
                    "kind": "execute",
                    "input": {"command": "ls"},
                    "output": "notes.txt",
                }
            ]
        }
    ],
    indirect=True,
)
def test_a_tool_call_is_a_step_named_by_osiris(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "What is here?")
    called, finished, _ = answer(engine, session)
    assert isinstance(called, ToolCalled)
    assert (called.call, called.name, called.input) == (
        "call-1",
        Action.COMMAND,
        {"command": "ls"},
    )
    assert finished == ToolFinished(session, "call-1", "notes.txt")


@pytest.mark.parametrize("engine", [{"title": "Files here"}], indirect=True)
def test_a_conversation_has_the_title_the_agent_gives(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    assert engine.conversations() == [
        Past(session, "Files here", tmp_path, 1797076800.0, "fake")
    ]


@pytest.mark.parametrize(
    "engine", [{"answer": ["Working"], "hold": True}], indirect=True
)
def test_stop_ends_a_running_answer(engine: AcpEngine, tmp_path: Path) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "Count to a million")
    assert seen.get(timeout=10) == Text(session, "Working")
    engine.stop(session)
    assert seen.get(timeout=10) == Stopped(session)


@pytest.mark.parametrize("engine", [{"answer": ["Hello"]}], indirect=True)
def test_every_message_with_the_agent_cli_is_in_the_log(
    engine: AcpEngine, log: Log, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "Hi")
    answer(engine, session)
    methods = [
        (fields["direction"], fields["message"].get("method"))
        for kind, fields in log.entries
        if kind == "acp" and isinstance(fields["message"], dict)
    ]
    assert ("outgoing", "session/prompt") in methods
    assert ("incoming", "session/update") in methods


def test_closing_the_engine_stops_the_agent_cli(log: Log) -> None:
    started: list[ChildProcess] = []

    class Watched:
        def start(self, *argv: str, **given: Any) -> ChildProcess:
            started.append(SubprocessChildren().start(*argv, **given))
            return started[-1]

    cli = AgentCli("fake", (sys.executable, str(FAKE), "{}"))
    connect(cli, Watched(), log).close()
    assert not started[0].running


@pytest.mark.parametrize("engine", [{"answer": ["Hello"]}], indirect=True)
def test_it_takes_the_calls_as_the_engine_port_makes_them(
    engine: AcpEngine, tmp_path: Path
) -> None:
    ready: list[bool] = []
    events = engine.events(lambda: ready.append(True))
    session = engine.start(None, tmp_path)
    engine.send(session, "Hi", ())
    assert next(events) == Text(session, "Hello")
    assert ready == [True]


@pytest.mark.parametrize("engine", [{"error": "Plan limit reached"}], indirect=True)
def test_an_error_from_the_agent_fails_the_answer(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "Hi")
    (failed,) = answer(engine, session)
    assert isinstance(failed, Failed)
    assert "Plan limit reached" in failed.message


@pytest.mark.parametrize(
    "engine", [{"answer": ["Working"], "die": True}], indirect=True
)
def test_an_agent_that_dies_fails_its_answers_and_ends_the_events(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "Hi")
    seen: list[Event] = []
    reader = threading.Thread(target=lambda: seen.extend(engine.events()), daemon=True)
    reader.start()
    reader.join(timeout=10)
    assert not reader.is_alive(), "the events did not end"
    assert seen[0] == Text(session, "Working")
    assert [type(event) for event in seen[1:]] == [Failed]


def test_closing_the_engine_leaves_no_thread_or_pipe_open(log: Log) -> None:
    cli = AgentCli("fake", (sys.executable, str(FAKE), "{}"))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        connect(cli, SubprocessChildren(), log).close()
        gc.collect()
    assert not [w for w in caught if issubclass(w.category, ResourceWarning)]
    assert "acp" not in [thread.name for thread in threading.enumerate()]


def test_an_agent_that_will_not_open_acp_is_an_engine_error(log: Log) -> None:
    started: list[ChildProcess] = []

    class Watched:
        def start(self, *argv: str, **given: Any) -> ChildProcess:
            started.append(SubprocessChildren().start(*argv, **given))
            return started[-1]

    cli = AgentCli("fake", (sys.executable, "-c", "pass"))
    with pytest.raises(EngineError):
        connect(cli, Watched(), log)
    assert not started[0].running
    assert "acp" not in [thread.name for thread in threading.enumerate()]


@pytest.mark.parametrize("engine", [{"answer": ["Hello"]}], indirect=True)
def test_each_message_of_a_session_is_logged_with_its_session(
    engine: AcpEngine, log: Log, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "Hi")
    answer(engine, session)
    prompts = [
        fields
        for kind, fields in log.entries
        if kind == "acp"
        and isinstance(fields["message"], dict)
        and fields["message"].get("method") in ("session/prompt", "session/update")
    ]
    assert prompts
    assert all(fields.get("session") == session for fields in prompts)


@pytest.mark.parametrize(
    "engine",
    [
        {
            "answer": [
                {
                    "id": "call-1",
                    "name": "Shell",
                    "output": "No such file",
                    "fails": True,
                }
            ]
        }
    ],
    indirect=True,
)
def test_a_failed_tool_call_ends_its_step_with_the_error(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "Read it")
    _, finished, _ = answer(engine, session)
    assert finished == ToolFinished(session, "call-1", "", error="No such file")


@pytest.mark.parametrize(
    "engine", [{"answer": ["Working"], "die": True}], indirect=True
)
def test_calls_to_a_dead_agent_are_engine_errors(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "Hi")
    answer(engine, session)
    with pytest.raises(EngineError):
        engine.conversations()
    with pytest.raises(EngineError):
        engine.stop(session)
    with pytest.raises(EngineError):
        engine.start(directory=tmp_path)


def test_close_ends_when_the_agents_output_outlives_it(
    log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(running_agent, "_END_SECONDS", 0.5)
    cli = AgentCli("fake", (sys.executable, str(FAKE), json.dumps({"linger": True})))
    engine = connect(cli, SubprocessChildren(), log)
    closing = threading.Thread(target=engine.close, daemon=True)
    closing.start()
    closing.join(timeout=10)
    assert not closing.is_alive(), "close did not end"


@pytest.mark.parametrize("engine", [{"silent": True}], indirect=True)
def test_a_call_the_agent_does_not_answer_is_an_engine_error_in_time(
    engine: AcpEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(acp_engine_module, "_CALL_SECONDS", 0.5)
    with pytest.raises(EngineError, match="did not answer"):
        engine.conversations()


@pytest.mark.parametrize(
    "engine", [{"answer": ["Working"], "die": True}], indirect=True
)
def test_sending_to_a_dead_agent_is_an_engine_error(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "Hi")
    list(engine.events())
    with pytest.raises(EngineError):
        engine.send(session, "Are you there?")


def test_an_agent_that_never_opens_acp_times_out_cleanly(
    log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(acp_engine_module, "_OPEN_SECONDS", 0.5)
    cli = AgentCli("fake", (sys.executable, str(FAKE), '{"silent_start": true}'))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(EngineError, match=r"did not open ACP in 0\.5 seconds"):
            connect(cli, SubprocessChildren(), log)
        gc.collect()
    assert not [w for w in caught if issubclass(w.category, ResourceWarning)]


def test_a_closed_engine_stops_its_agent_once_and_refuses_calls(
    log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    stops: list[str] = []

    class Counted:
        def start(self, *argv: str, **given: Any) -> ChildProcess:
            child = SubprocessChildren().start(*argv, **given)
            stop = child.stop

            def counted() -> None:
                stops.append("stop")
                stop()

            monkeypatch.setattr(child, "stop", counted)
            return child

    engine = connect(
        AgentCli("fake", (sys.executable, str(FAKE), "{}")), Counted(), log
    )
    engine.close()
    engine.close()
    assert stops == ["stop"]
    with pytest.raises(EngineError):
        engine.send("ses", "Hi")


@pytest.mark.parametrize(
    "engine", [{"answer": ["Working"], "hold": True}], indirect=True
)
def test_an_answer_cut_off_by_close_is_stopped(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    engine.send(session, "Wait")
    seen = reading(engine)
    assert seen.get(timeout=10) == Text(session, "Working")
    engine.close()
    assert seen.get(timeout=10) == Stopped(session)


def test_an_agent_cli_that_is_not_installed_did_not_start(log: Log) -> None:
    cli = AgentCli("fake", ("/nonexistent/agent",))
    with pytest.raises(EngineError, match="fake did not start"):
        connect(cli, SubprocessChildren(), log)
    assert "acp" not in [thread.name for thread in threading.enumerate()]


def test_a_process_that_cannot_be_started_is_an_engine_error(log: Log) -> None:
    class Refusing:
        def start(self, *argv: str, **given: Any) -> ChildProcess:
            raise OSError("no processes left")

    with pytest.raises(EngineError, match="fake did not start: no processes left"):
        connect(AgentCli("fake", ("agent",)), Refusing(), log)
    assert "acp" not in [thread.name for thread in threading.enumerate()]


ASKS = {
    "answer": [
        {
            "id": "call-1",
            "name": "Shell",
            "title": "ls",
            "kind": "execute",
            "ask": ["allow_once", "reject_once"],
        }
    ]
}


@pytest.mark.parametrize("engine", [ASKS], indirect=True)
def test_a_permission_request_waits_for_the_harness(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "What is here?")
    assert isinstance(seen.get(timeout=10), ToolCalled)
    assert seen.get(timeout=10) == ToolRequested(
        session, "call-1", Action.COMMAND, ("ls",), "call-1", always=False
    )


@pytest.mark.parametrize("engine", [ASKS], indirect=True)
@pytest.mark.parametrize(
    ("reply", "option"),
    [(Reply.ONCE, "allow_once"), (Reply.REJECT, "reject_once")],
)
def test_allow_and_deny_answer_with_the_agents_options(
    engine: AcpEngine, tmp_path: Path, reply: Reply, option: str
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "What is here?")
    seen.get(timeout=10)
    seen.get(timeout=10)
    engine.reply(session, "call-1", reply, "")
    assert seen.get(timeout=10) == Text(session, option)


ASKS_ALWAYS = {
    "answer": [
        {
            "id": "call-1",
            "name": "Shell",
            "title": "ls",
            "ask": ["allow_once", "allow_always", "reject_once"],
        }
    ]
}


@pytest.mark.parametrize("engine", [ASKS_ALWAYS], indirect=True)
def test_always_allow_is_offered_when_the_agent_offers_it(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "What is here?")
    seen.get(timeout=10)
    requested = seen.get(timeout=10)
    assert isinstance(requested, ToolRequested)
    assert requested.always
    engine.reply(session, "call-1", Reply.ALWAYS, "")
    assert seen.get(timeout=10) == Text(session, "allow_always")


UNNAMED = {
    "answer": [
        {"id": "call-1", "name": "Teleport", "title": "Go", "ask": ["allow_once"]}
    ]
}


@pytest.mark.parametrize("engine", [UNNAMED], indirect=True)
def test_a_request_for_a_tool_osiris_cannot_name_says_so(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "Go")
    seen.get(timeout=10)
    requested = seen.get(timeout=10)
    assert isinstance(requested, ToolRequested)
    assert (requested.action, requested.named) == ("Teleport", False)


@pytest.mark.parametrize("engine", [ASKS], indirect=True)
def test_stop_answers_a_waiting_request_as_cancelled(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "What is here?")
    seen.get(timeout=10)
    seen.get(timeout=10)
    engine.stop(session)
    assert seen.get(timeout=10) == Text(session, "cancelled")


@pytest.mark.parametrize("engine", [{"deaf": True}], indirect=True)
def test_close_ends_when_a_deaf_agent_leaves_a_question_unsent(
    engine: AcpEngine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(running_agent, "_END_SECONDS", 0.5)
    session = engine.start(directory=tmp_path)
    engine.send(session, "Stop listening")
    engine.send(session, "x" * 1_000_000)
    closing = threading.Thread(target=engine.close, daemon=True)
    closing.start()
    closing.join(timeout=10)
    assert not closing.is_alive(), "close did not end"


def test_the_events_end_even_when_close_fails(
    log: Log, monkeypatch: pytest.MonkeyPatch
) -> None:
    ended = running_agent.RunningAgent.end

    async def fails(self: running_agent.RunningAgent) -> None:
        await ended(self)
        raise RuntimeError("could not end")

    async def never(self: AcpEngine) -> None:
        """A watch the loop's stop cancels before it ends the events."""
        await asyncio.Event().wait()

    monkeypatch.setattr(running_agent.RunningAgent, "end", fails)
    monkeypatch.setattr(AcpEngine, "_watch", never)
    engine = connect(
        AgentCli("fake", (sys.executable, str(FAKE), "{}")), SubprocessChildren(), log
    )
    with pytest.raises(RuntimeError):
        engine.close()
    reading = threading.Thread(target=lambda: list(engine.events()), daemon=True)
    reading.start()
    reading.join(timeout=10)
    assert not reading.is_alive(), "the events did not end"


def test_stopping_the_loop_cancels_its_unfinished_work() -> None:
    loop = loop_thread.LoopThread()
    waiting = loop.submit(asyncio.Event().wait())
    loop.stop()
    assert waiting.cancelled()


def _asks(*kinds: str) -> dict[str, Any]:
    return {
        "answer": [{"id": "call-1", "name": "Shell", "title": "ls", "ask": list(kinds)}]
    }


@pytest.mark.parametrize(
    ("engine", "reply", "option"),
    [
        (_asks("allow_once", "reject_once"), Reply.ALWAYS, "allow_once"),
        (_asks("allow_always", "reject_always"), Reply.REJECT, "reject_always"),
        (_asks("allow_always", "reject_always"), Reply.ONCE, "cancelled"),
    ],
    indirect=["engine"],
)
def test_a_reply_the_agent_did_not_offer_still_answers_it(
    engine: AcpEngine, tmp_path: Path, reply: Reply, option: str
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "What is here?")
    seen.get(timeout=10)
    seen.get(timeout=10)
    engine.reply(session, "call-1", reply, "")
    assert seen.get(timeout=10) == Text(session, option)


def _place(log: Log, found: Callable[[dict[str, Any]], bool]) -> int:
    messages = [fields["message"] for kind, fields in log.entries if kind == "acp"]
    return next(i for i, m in enumerate(messages) if isinstance(m, dict) and found(m))


@pytest.mark.parametrize("engine", [ASKS], indirect=True)
def test_stop_cancels_the_turn_before_it_answers_what_waits(
    engine: AcpEngine, log: Log, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "What is here?")
    seen.get(timeout=10)
    seen.get(timeout=10)
    engine.stop(session)
    seen.get(timeout=10)
    cancelled = _place(log, lambda m: m.get("method") == "session/cancel")
    answered = _place(
        log, lambda m: m.get("result", {}).get("outcome") == {"outcome": "cancelled"}
    )
    assert cancelled < answered


@pytest.mark.parametrize("engine", [{"answer": ["Hello"]}], indirect=True)
def test_a_reply_to_a_request_that_does_not_wait_says_so(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    with pytest.raises(EngineError, match="no request call-9 waits"):
        engine.reply(session, "call-9", Reply.ONCE, "")


TWO_ALWAYS = {
    "answer": [
        {
            "id": "call-1",
            "name": "Shell",
            "title": "ls",
            "ask": [
                "allow_once",
                {"id": "always-auto", "kind": "allow_always"},
                {"id": "always-bypass", "kind": "allow_always"},
                "reject_once",
            ],
        }
    ]
}


@pytest.mark.parametrize("engine", [TWO_ALWAYS], indirect=True)
def test_always_allow_is_not_taken_when_the_agent_offers_two(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "What is here?")
    seen.get(timeout=10)
    requested = seen.get(timeout=10)
    assert isinstance(requested, ToolRequested)
    assert not requested.always
    engine.reply(session, "call-1", Reply.ALWAYS, "")
    assert seen.get(timeout=10) == Text(session, "allow_once")


LEAVE_PLAN = {
    "answer": [
        {
            "id": "call-1",
            "name": "ExitPlanMode",
            "title": "Ready to code?",
            "kind": "switch_mode",
            "ask": [
                "allow_once",
                {"id": "exit-plan-bypass", "kind": "allow_always"},
                "reject_once",
            ],
        }
    ]
}


@pytest.mark.parametrize("engine", [LEAVE_PLAN], indirect=True)
def test_always_allow_is_not_taken_for_a_switch_of_mode(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "Make a plan")
    seen.get(timeout=10)
    requested = seen.get(timeout=10)
    assert isinstance(requested, ToolRequested)
    assert not requested.always
    engine.reply(session, "call-1", Reply.ALWAYS, "")
    assert seen.get(timeout=10) == Text(session, "allow_once")


@pytest.mark.parametrize("engine", [{"say_forms": True}], indirect=True)
def test_thoth_tells_the_agent_it_can_show_forms(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "Can you ask me things?")
    assert seen.get(timeout=10) == Text(session, "forms")


COLOUR = {
    "message": "Which colour?",
    "schema": {
        "type": "object",
        "properties": {
            "question_0": {
                "type": "string",
                "title": "Colour",
                "oneOf": [
                    {"const": "Red", "title": "Red", "description": "Warm"},
                    {"const": "Blue", "title": "Blue"},
                ],
            }
        },
    },
}


@pytest.mark.parametrize("engine", [{"answer": [{"form": COLOUR}]}], indirect=True)
def test_a_question_to_the_person_shows_as_a_form(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "Paint the shed")
    asked = seen.get(timeout=10)
    assert isinstance(asked, FormAsked)
    assert asked.session == session
    assert asked.fields == (
        FormField(
            "question_0",
            "Colour",
            "Which colour?",
            (Choice("Red", "Red", "Warm"), Choice("Blue", "Blue")),
        ),
    )


@pytest.mark.parametrize(
    "engine", [{"answer": [{"form": COLOUR}, "Painted"]}], indirect=True
)
def test_the_persons_answer_reaches_the_agent_and_it_goes_on(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "Paint the shed")
    asked = seen.get(timeout=10)
    assert isinstance(asked, FormAsked)
    engine.answer_form(session, asked.form, {"question_0": "Blue"})
    said = seen.get(timeout=10)
    assert isinstance(said, Text)
    assert json.loads(said.delta) == {
        "action": "accept",
        "content": {"question_0": "Blue"},
    }
    assert seen.get(timeout=10) == Text(session, "Painted")


@pytest.mark.parametrize("engine", [{"answer": [{"form": COLOUR}]}], indirect=True)
def test_stop_cancels_a_waiting_form(engine: AcpEngine, tmp_path: Path) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "Paint the shed")
    assert isinstance(seen.get(timeout=10), FormAsked)
    engine.stop(session)
    said = seen.get(timeout=10)
    assert isinstance(said, Text)
    assert json.loads(said.delta) == {"action": "cancel", "content": None}


def until(seen: queue.Queue[Event], last: Event) -> list[Event]:
    """The events read, up to and with ``last``."""
    events = [seen.get(timeout=10)]
    while events[-1] != last:
        events.append(seen.get(timeout=10))
    return events


QUEUE = {"echo": True, "answer": [{"id": "call-1", "ask": ["allow_once"]}]}


@pytest.mark.parametrize("engine", [QUEUE], indirect=True)
def test_a_message_sent_during_an_answer_waits_until_it_ends(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    assert isinstance(seen.get(timeout=10), ToolCalled)
    assert isinstance(seen.get(timeout=10), ToolRequested)
    second = engine.send(session, "second")
    engine.reply(session, "call-1", Reply.ONCE, "")
    events = until(seen, Text(session, "heard: second"))
    assert events.index(Finished(session)) < events.index(Delivered(session, second))


@pytest.mark.parametrize(
    "engine",
    [
        {
            "echo": True,
            "answer": [
                {"id": "call-1", "ask": ["allow_once"]},
                {"fail": "Rate limited"},
            ],
        }
    ],
    indirect=True,
)
def test_a_message_that_waits_is_sent_when_the_answer_fails(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    assert isinstance(seen.get(timeout=10), ToolCalled)
    assert isinstance(seen.get(timeout=10), ToolRequested)
    second = engine.send(session, "second")
    engine.reply(session, "call-1", Reply.ONCE, "")
    events = until(seen, Text(session, "heard: second"))
    failed = Failed(session, "Rate limited")
    assert events.index(failed) < events.index(Delivered(session, second))


@pytest.mark.parametrize("engine", [QUEUE], indirect=True)
def test_a_message_taken_back_before_the_answer_ends_is_never_sent(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    assert isinstance(seen.get(timeout=10), ToolCalled)
    assert isinstance(seen.get(timeout=10), ToolRequested)
    engine.withdraw(session, engine.send(session, "second"))
    engine.reply(session, "call-1", Reply.ONCE, "")
    until(seen, Finished(session))
    engine.send(session, "third")
    events = until(seen, Text(session, "heard: third"))
    assert Text(session, "heard: second") not in events


def test_taking_back_a_message_that_no_longer_waits_says_so(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    with pytest.raises(EngineError, match="no longer waits"):
        engine.withdraw(session, "gone")


@pytest.mark.parametrize("engine", [{"echo": True, "hold": True}], indirect=True)
def test_send_now_stops_the_answer_and_sends_when_the_agent_cannot_steer(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    second = engine.send(session, "second")
    assert engine.cut_in(session)  # A Stopped follows.
    events = until(seen, Text(session, "heard: second"))
    assert events.index(Stopped(session)) < events.index(Delivered(session, second))


STEERS = {"echo": True, "hold": True, "steering": True}


@pytest.mark.parametrize("engine", [STEERS], indirect=True)
def test_send_now_steers_the_answer_when_the_agent_can(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    second = engine.send(session, "second")
    assert not engine.cut_in(session)  # No Stopped follows.
    events = until(seen, Delivered(session, second))
    assert Text(session, "steered: second") in events
    assert Stopped(session) not in events


@pytest.mark.parametrize("engine", [{**QUEUE, "steering": "late"}], indirect=True)
def test_a_message_steered_too_late_is_sent_when_the_answer_ends(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    assert isinstance(seen.get(timeout=10), ToolCalled)
    assert isinstance(seen.get(timeout=10), ToolRequested)
    second = engine.send(session, "second")
    engine.cut_in(session)
    engine.reply(session, "call-1", Reply.ONCE, "")
    events = until(seen, Text(session, "heard: second"))
    assert events.index(Finished(session)) < events.index(Delivered(session, second))


HOLDS = {"echo": True, "hold": True}


@pytest.mark.parametrize("engine", [HOLDS], indirect=True)
def test_a_stop_the_person_makes_sends_nothing_that_waits(
    engine: AcpEngine, tmp_path: Path
) -> None:
    """The window takes the waiting messages back into the composer."""
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    second = engine.send(session, "second")
    engine.stop(session)
    until(seen, Stopped(session))
    engine.withdraw(session, second)
    engine.send(session, "third")
    events = until(seen, Text(session, "heard: third"))
    assert Text(session, "heard: second") not in events


@pytest.mark.parametrize("engine", [HOLDS], indirect=True)
def test_send_now_with_nothing_waiting_leaves_the_answer_alone(
    engine: AcpEngine, tmp_path: Path
) -> None:
    """The message was sent as its own answer as the last one ended; a stop
    now would cut off its answer instead."""
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    assert not engine.cut_in(session)
    engine.send(session, "second")
    engine.stop(session)
    assert until(seen, Stopped(session)) == [Stopped(session)]


@pytest.mark.parametrize("engine", [HOLDS], indirect=True)
def test_send_now_that_stops_the_answer_sends_everything_that_waits(
    engine: AcpEngine, tmp_path: Path
) -> None:
    """As steering takes them all in, so the two paths agree."""
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    second, third = engine.send(session, "second"), engine.send(session, "third")
    engine.cut_in(session)
    events = until(seen, Text(session, "heard: second + third"))
    delivered = [event for event in events if isinstance(event, Delivered)]
    assert delivered == [Delivered(session, second), Delivered(session, third)]


@pytest.mark.parametrize("engine", [{**STEERS, "steering": "ends"}], indirect=True)
def test_messages_steered_as_the_answer_ends_are_sent_in_order(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    second, third = engine.send(session, "second"), engine.send(session, "third")
    engine.cut_in(session)
    events = until(seen, Text(session, "heard: third"))
    assert events.index(Delivered(session, second)) < events.index(
        Text(session, "heard: second")
    )
    assert events.index(Text(session, "heard: second")) < events.index(
        Delivered(session, third)
    )


@pytest.mark.parametrize("engine", [{**STEERS, "steering": "fails"}], indirect=True)
def test_a_message_the_agent_fails_to_steer_in_still_waits(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "first")
    until(seen, Text(session, "heard: first"))
    second = engine.send(session, "second")
    with pytest.raises(EngineError, match="Session ended"):
        engine.cut_in(session)
    engine.withdraw(session, second)


@pytest.mark.parametrize(
    "engine", [{"answer": [{"usage": {"used": 2000, "size": 200000}}]}], indirect=True
)
def test_the_context_in_use_is_what_the_agent_last_reported(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "How full are you?")
    until(seen, Finished(session))
    use = engine.context_use(session)
    assert (use.used, use.window) == (2000, 200000)


@pytest.mark.parametrize(
    "engine",
    [{"answer": ["Hello there", {"usage": {"used": 2000, "size": 200000}}]}],
    indirect=True,
)
def test_each_kinds_share_of_the_context_is_estimated_from_its_text(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "How full are you?")
    until(seen, Finished(session))
    sizes = {"instructions": 0, "questions": 4, "answers": 2, "tools": 0}
    assert engine.context_use(session) == ContextUse(sizes, 2000, window=200000)


@pytest.mark.parametrize(
    "engine",
    [
        {
            "answer": [
                {"id": "call-1", "output": "x" * 40},
                {"usage": {"used": 90, "size": 100}},
            ]
        }
    ],
    indirect=True,
)
def test_what_a_tool_gives_back_counts_as_tools(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "")
    until(seen, Finished(session))
    assert engine.context_use(session).sizes["tools"] == 10


FIVE_HOURS = {"rateLimitType": "five_hour", "utilization": 0.9, "resetsAt": 1700000000}


@pytest.mark.parametrize(
    "engine",
    [
        {
            "answer": [
                {
                    "usage": {
                        "used": 2,
                        "size": 200000,
                        "cost": {"amount": 0.25, "currency": "USD"},
                        "_meta": {"_claude/rateLimit": FIVE_HOURS},
                    }
                }
            ]
        }
    ],
    indirect=True,
)
def test_a_plan_limit_the_agent_reports_is_an_event_and_its_cost_is_not(
    engine: AcpEngine, tmp_path: Path
) -> None:
    session = engine.start(directory=tmp_path)
    seen = reading(engine)
    engine.send(session, "How much is left?")
    events = until(seen, Finished(session))
    assert events == [
        PlanUsed(session, "five_hour", 0.9, 1700000000.0),
        Finished(session),
    ]

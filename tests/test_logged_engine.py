"""The logged Engine writes what Thoth sends and hears to the Thoth log, around
any Engine, so a new Engine is logged with no code of its own."""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest
from osiris.platform import FakeFileSystem

from tests.test_harness import GPT, HOME, NOON, FakeEngine
from thoth.conversations import LoggedEngine
from thoth.engine import Engine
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

    message = subject.send("ses_1", "hello")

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


@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("start", (GPT, HOME)),
        ("revert", ("ses_1", "msg_1")),
        ("keep_revert", ("ses_1",)),
        ("cancel_revert", ("ses_1",)),
        ("stop", ("ses_1",)),
        ("switch_model", ("ses_1", GPT)),
        ("rename", ("ses_1", "Calm")),
        ("archive", ("ses_1",)),
        ("where", ("ses_1",)),
        ("move", ("ses_1", HOME)),
        ("conversations", ()),
        ("history", ("ses_1",)),
        ("attach_tools", ("osiris", ["tool_server"], HOME)),
        ("has_tools", ("osiris", HOME)),
        ("action", ("osiris", "apply_theme")),
    ],
)
def test_a_call_it_does_not_log_is_passed_on_as_it_is(
    name: str, args: tuple[object, ...]
) -> None:
    spy, files = Spy(), FakeFileSystem()
    log = HarnessLog(files, HOME / LOG_FILE, clock=lambda: NOON)
    subject = LoggedEngine(spy, log, set())

    assert getattr(subject, name)(*args) == (name, args)
    assert spy.calls == [(name, args)]
    assert entries(files) == []

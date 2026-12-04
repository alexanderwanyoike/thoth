"""The logged Engine writes what Thoth sends and hears to the Thoth log, around
any Engine, so a new Engine is logged with no code of its own."""

from __future__ import annotations

import json

from osiris.platform import FakeFileSystem

from tests.test_harness import HOME, NOON, FakeEngine
from thoth.conversations import LoggedEngine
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

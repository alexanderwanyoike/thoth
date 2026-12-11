"""Asking for and answering an admin password are use cases in permissions.
The password goes to sudo's helper only: never to a model, the log or a
file (ADR 0018)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from osiris.platform import FakeFileSystem
from osiris.platform.processes import FakeProcesses, Process

from tests.test_harness import asking_the_person
from thoth.bootstrap.not_connected import NotConnected
from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.permissions import AdminOutcome, AdminRequests
from thoth.permissions.domain import (
    HELPER_ARGV,
    NOT_THE_AGENTS,
    REFUSED,
    Show,
    request_of,
)

HOME = Path("/home/tester")
ME = 1000
SUDO_LINE = ("/usr/bin/sudo", "-k", "-A", "pacman", "-S", "cowsay")
COMMAND = ["pacman", "-S", "cowsay"]


def process(
    pid: int,
    parent: int,
    name: str,
    *cmdline: str,
    euid: int = ME,
    exe: str | None = None,
) -> Process:
    return Process(pid, parent, name, ME, euid, tuple(cmdline), exe)


PROCESSES = FakeProcesses({
    50: process(50, 1, "opencode", "/usr/bin/opencode", "serve", "--service",
                exe="/usr/bin/opencode"),
    100: process(100, 50, "bash", "/usr/bin/bash", "-c", "sudo pacman -S cowsay",
                 exe="/usr/bin/bash"),
    200: process(200, 100, "sudo", *SUDO_LINE, euid=0),
    300: process(300, 200, "askpass", *HELPER_ARGV, "[sudo] password: ",
                 exe="/usr/bin/python3.14"),
    400: process(400, 100, "steal", "/home/tester/steal", exe="/home/tester/steal"),
})  # fmt: skip


class Sudo(Harness):
    """A Harness whose session ses_1 runs sudo now."""

    def running_sudo(self) -> str | None:
        return "ses_1"


class Call:
    """The helper's waiting D-Bus call."""

    def __init__(self) -> None:
        self.allowed: list[str] = []
        self.denied = 0
        self.refused: list[str] = []

    def allow(self, password: str) -> None:
        self.allowed.append(password)

    def deny(self) -> None:
        self.denied += 1

    def refuse(self, error: str, reason: str) -> None:
        self.refused.append(error)


def test_the_password_reaches_the_helper_only_never_the_log_or_a_file() -> None:
    files = FakeFileSystem()
    log = HarnessLog(files, HOME / "log.jsonl")
    harness = Sudo(
        NotConnected().engine,
        directory=HOME,
        policy=asking_the_person(log),
        connected=False,
    )
    requests, call = AdminRequests(PROCESSES, harness, log, uid=ME), Call()
    requests.ask(
        300, COMMAND, call, engines=frozenset({50}), known=lambda _session: True
    )

    requests.answer("ses_1", "hunter2")

    assert call.allowed == ["hunter2"]
    assert files.files, "the answer is logged"
    assert all("hunter2" not in text for text in files.files.values())


class Sessions:
    def __init__(self, sudo: str | None = "ses_1") -> None:
        self.sudo = sudo

    def running_sudo(self) -> str | None:
        return self.sudo


class Log:
    def __init__(self) -> None:
        self.written: list[tuple[str, dict[str, object]]] = []

    def write(self, kind: str, **fields: object) -> None:
        self.written.append((kind, fields))


def asked(
    caller: int = 300,
    *,
    engines: frozenset[int] = frozenset({50}),
    known: bool = True,
    processes: FakeProcesses = PROCESSES,
) -> tuple[AdminRequests, Call, Log, Show | None]:
    log, call = Log(), Call()
    requests = AdminRequests(processes, Sessions(), log, uid=ME)
    shown = requests.ask(
        caller, COMMAND, call, engines=engines, known=lambda _session: known
    )
    return requests, call, log, shown


def test_the_agents_sudo_is_shown_in_its_conversation() -> None:
    _, call, _, shown = asked()

    assert shown is not None
    assert shown.request.expires_at is not None
    assert shown == Show(
        replace(
            request_of(SUDO_LINE),
            expires_at=shown.request.expires_at,
            request_id=shown.request.request_id,
        ),
        "ses_1",
    )
    assert (call.allowed, call.denied, call.refused) == ([], 0, [])


def test_attack_a_caller_that_is_not_the_helper_is_refused() -> None:
    _, call, _, shown = asked(caller=400)

    assert (shown, call.refused) == (None, [REFUSED])


def test_a_sudo_that_is_not_the_agents_is_left_to_the_helper() -> None:
    _, call, _, shown = asked(engines=frozenset({999}))

    assert (shown, call.refused) == (None, [NOT_THE_AGENTS])


def test_a_conversation_the_window_does_not_have_is_left_to_the_helper() -> None:
    _, call, _, shown = asked(known=False)

    assert (shown, call.refused) == (None, [NOT_THE_AGENTS])


def test_a_second_request_while_one_waits_is_denied() -> None:
    requests, first, _, _ = asked()
    second = Call()

    shown = requests.ask(
        300, COMMAND, second, engines=frozenset({50}), known=lambda _s: True
    )

    assert (shown, second.denied, first.denied) == (None, 1, 0)


def test_a_request_is_answered_once() -> None:
    requests, call, log, _ = asked()

    assert requests.answer("ses_1", "hunter2") is AdminOutcome.ANSWERED
    assert requests.answer("ses_1", "hunter2") is AdminOutcome.MISSING
    assert (call.allowed, call.denied) == (["hunter2"], 0)
    assert [(f["session"], f["approved"]) for _, f in log.written] == [("ses_1", True)]


@pytest.mark.parametrize(("password", "approved"), [("hunter2", True), (None, False)])
def test_an_answer_is_logged_without_the_password(
    password: str | None, *, approved: bool
) -> None:
    sessions, log = Sessions(), Log()
    requests = AdminRequests(PROCESSES, sessions, log, uid=ME)
    requests.ask(
        300, COMMAND, Call(), engines=frozenset({50}), known=lambda _session: True
    )

    requests.answer("ses_1", password)

    assert log.written == [
        (
            "admin",
            {
                "session": "ses_1",
                "command": COMMAND,
                "user": "root",
                "approved": approved,
            },
        )
    ]


def test_nothing_waiting_is_no_answer() -> None:
    requests = AdminRequests(PROCESSES, Sessions(), Log(), uid=ME)

    assert requests.answer("ses_1", "hunter2") is AdminOutcome.MISSING


def test_attack_a_debugger_attached_while_it_waits_gets_no_password() -> None:
    """Checked again before the password leaves: the agent's shell, the
    helper's ancestor, may attach to it while the person reads the card."""
    processes = FakeProcesses(dict(PROCESSES.table))
    requests, call, log, _ = asked(processes=processes)
    helper = processes.table[300]
    processes.table[300] = Process(
        helper.pid, helper.parent, helper.name, helper.uid, helper.euid,
        helper.cmdline, helper.exe, tracer=100,
    )  # fmt: skip

    requests.answer("ses_1", "hunter2")

    assert (call.allowed, call.denied) == ([], 1)
    assert [f["approved"] for _, f in log.written] == [False]


def test_expiry_is_distinct_from_deny_and_rejects_a_late_password() -> None:
    now = [100.0]
    log, call = Log(), Call()
    requests = AdminRequests(PROCESSES, Sessions(), log, uid=ME, clock=lambda: now[0])
    shown = requests.ask(
        300, COMMAND, call, engines=frozenset({50}), known=lambda _session: True
    )
    assert shown is not None
    assert shown.request.expires_at == 390.0
    now[0] = 389.0
    assert not requests.expire("ses_1")
    now[0] = 390.0

    assert requests.answer("ses_1", "unused") is AdminOutcome.EXPIRED
    assert (call.allowed, call.denied) == ([], 0)
    assert call.refused == ["dev.osiris.Harness.Admin.Expired"]
    assert log.written[-1][1]["expired"] is True
    assert requests.answer("ses_1", None) is AdminOutcome.MISSING


def test_the_password_deadline_uses_elapsed_time_not_the_wall_clock() -> None:
    from time import monotonic

    before = monotonic()
    _, _, _, shown = asked()
    assert shown is not None and shown.request.expires_at is not None
    assert before + 290 <= shown.request.expires_at <= monotonic() + 290

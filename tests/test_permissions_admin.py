"""Asking for and answering an admin password are use cases in permissions.
The password goes to sudo's helper only: never to a model, the log or a
file (ADR 0018)."""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FakeFileSystem
from osiris.platform.processes import FakeProcesses, Process

from thoth import admin
from thoth.bootstrap.not_connected import NotConnected
from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.permissions import AdminRequests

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
    300: process(300, 200, "askpass", *admin.HELPER_ARGV, "[sudo] password: ",
                 exe="/usr/bin/python3.14"),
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
    harness = Sudo(
        NotConnected().engine,
        HarnessLog(files, HOME / "log.jsonl"),
        directory=HOME,
        connected=False,
    )
    requests, call = AdminRequests(PROCESSES, harness, uid=ME), Call()
    requests.ask(300, COMMAND, call, engine=50, known=lambda _session: True)

    requests.answer("ses_1", "hunter2")

    assert call.allowed == ["hunter2"]
    assert files.files, "the answer is logged"
    assert all("hunter2" not in text for text in files.files.values())

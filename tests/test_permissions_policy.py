"""How a request is answered is one policy: Auto mode allows it at once,
and otherwise the person is asked."""

from __future__ import annotations

from thoth.engine import ToolRequested
from thoth.permissions import (
    Allowed,
    Asking,
    AskThePerson,
    AutoMode,
    Policies,
    TurnAutoMode,
)

REQUEST = ToolRequested("ses_1", "per_1", "shell", ("ls /etc",), "call_1", ("ls *",))


class Harness:
    def __init__(self) -> None:
        self.allowed: list[ToolRequested] = []
        self.waiting = [Allowed("ses_2", "edit", ("a.txt",))]
        self.restarted = 0

    def allow_waiting(self) -> list[Allowed]:
        allowed, self.waiting = self.waiting, []
        return allowed

    def restart_tools_once_idle(self) -> None:
        self.restarted += 1

    def allow_once(self, requested: ToolRequested) -> None:
        self.allowed.append(requested)


class Log:
    def __init__(self) -> None:
        self.lines: list[tuple[str, dict[str, object]]] = []

    def write(self, kind: str, **fields: object) -> None:
        self.lines.append((kind, fields))


def test_auto_mode_allows_a_request_once_and_logs_it() -> None:
    harness, log = Harness(), Log()

    decision = AutoMode(harness, log).request(REQUEST)

    assert decision == Allowed("ses_1", "shell", ("ls /etc",), "call_1")
    assert harness.allowed == [REQUEST]
    assert log.lines == [
        (
            "allowed",
            {
                "session": "ses_1",
                "action": "shell",
                "resources": ["ls /etc"],
                "by": "auto mode",
            },
        )
    ]


def test_asking_the_person_holds_the_request_for_them_and_logs_it() -> None:
    log = Log()

    decision = AskThePerson(log).request(REQUEST)

    assert decision == Asking(
        "ses_1", "per_1", "shell", ("ls /etc",), "call_1", ("ls *",)
    )
    assert log.lines == [
        ("asked", {"session": "ses_1", "action": "shell", "resources": ["ls /etc"]})
    ]


class Setting:
    def __init__(self, on: bool) -> None:
        self.on = on

    def auto_mode(self) -> bool:
        return self.on

    def turn(self, *, on: bool) -> None:
        self.on = on


def turning(on: bool) -> tuple[TurnAutoMode, Setting, Harness]:
    setting, harness, log = Setting(on=not on), Harness(), Log()
    policies = Policies(setting, AutoMode(harness, log), AskThePerson(log))
    return TurnAutoMode(setting, harness, policies), setting, harness


def test_the_policy_in_force_is_auto_mode_only_while_it_is_turned_on() -> None:
    auto, ask = AutoMode(Harness(), Log()), AskThePerson(Log())
    setting = Setting(on=True)
    policies = Policies(setting, auto, ask)

    assert policies.current() is auto
    setting.on = False
    assert policies.current() is ask


def test_turning_auto_mode_on_allows_what_already_waits_on_a_card() -> None:
    """The tool servers start again too, as they tell the model at start."""
    turn, setting, harness = turning(on=True)

    decisions = turn.turn(on=True)

    assert decisions == [Allowed("ses_2", "edit", ("a.txt",))]
    assert (setting.on, harness.restarted) == (True, 1)


def test_turning_auto_mode_off_leaves_what_waits_to_the_person() -> None:
    turn, setting, harness = turning(on=False)

    assert turn.turn(on=False) == []
    assert (setting.on, harness.restarted, len(harness.waiting)) == (False, 1, 1)

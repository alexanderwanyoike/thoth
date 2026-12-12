"""How a request is answered is one policy: Auto mode allows it at once,
and otherwise the person is asked."""

from __future__ import annotations

from thoth.engine import Action, ToolRequested
from thoth.permissions import (
    Allowed,
    Asking,
    AskThePerson,
    AutoMode,
    Policies,
    TurnAutoMode,
)

REQUEST = ToolRequested(
    "ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1", ("ls *",)
)


class Harness:
    def __init__(self) -> None:
        self.allowed: list[ToolRequested] = []
        self.waiting = [Allowed("ses_2", "edit", ("a.txt",))]
        self.done: list[str] = []

    def allow_waiting(self) -> list[Allowed]:
        self.done.append("freed")
        allowed, self.waiting = self.waiting, []
        return allowed

    def restart_tools_once_idle(self) -> None:
        self.done.append("restarted")

    def allow_once(self, requested: ToolRequested) -> None:
        self.allowed.append(requested)


class Log:
    def __init__(self) -> None:
        self.lines: list[tuple[str, dict[str, object]]] = []

    def write(self, kind: str, **fields: object) -> None:
        self.lines.append((kind, fields))


def test_auto_mode_allows_a_request_once_and_logs_it() -> None:
    harness, log = Harness(), Log()

    decision = AutoMode(harness, log, AskThePerson(log)).request(REQUEST)

    assert decision == Allowed("ses_1", Action.COMMAND, ("ls /etc",), "call_1")
    assert harness.allowed == [REQUEST]
    assert log.lines == [
        (
            "allowed",
            {
                "session": "ses_1",
                "action": Action.COMMAND,
                "resources": ["ls /etc"],
                "by": "auto mode",
            },
        )
    ]


def test_auto_mode_coming_into_force_logs_what_it_allows_of_what_waits() -> None:
    """The person did not answer those cards; Auto mode allowed them."""
    harness, log = Harness(), Log()

    allowed = AutoMode(harness, log, AskThePerson(log)).came_into_force()

    assert allowed == [Allowed("ses_2", "edit", ("a.txt",))]
    assert log.lines == [
        (
            "allowed",
            {
                "session": "ses_2",
                "action": "edit",
                "resources": ["a.txt"],
                "by": "auto mode",
            },
        )
    ]


def test_asking_the_person_holds_the_request_for_them_and_logs_it() -> None:
    log = Log()

    decision = AskThePerson(log).request(REQUEST)

    assert decision == Asking(
        "ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1", ("ls *",)
    )
    assert log.lines == [
        (
            "asked",
            {"session": "ses_1", "action": Action.COMMAND, "resources": ["ls /etc"]},
        )
    ]


def test_a_held_request_says_whether_the_engine_takes_always_allow() -> None:
    no_always = ToolRequested(
        "ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1", always=False
    )

    decision = AskThePerson(Log()).request(no_always)

    assert isinstance(decision, Asking)
    assert not decision.always


def test_auto_mode_asks_the_person_about_a_tool_osiris_cannot_name() -> None:
    harness, log = Harness(), Log()
    unnamed = ToolRequested(
        "ses_1", "per_1", "Teleport", ("Go",), "call_1", named=False
    )

    decision = AutoMode(harness, log, AskThePerson(log)).request(unnamed)

    assert isinstance(decision, Asking)
    assert harness.allowed == []


class Setting:
    def __init__(self, on: bool) -> None:
        self.on = on

    def auto_mode(self) -> bool:
        return self.on

    def turn(self, *, on: bool) -> None:
        self.on = on


def turning(on: bool) -> tuple[TurnAutoMode, Setting, Harness]:
    setting, harness, log = Setting(on=not on), Harness(), Log()
    policies = Policies(
        setting, AutoMode(harness, log, AskThePerson(log)), AskThePerson(log)
    )
    return TurnAutoMode(setting, harness, policies), setting, harness


def test_the_policy_in_force_is_auto_mode_only_while_it_is_turned_on() -> None:
    auto, ask = AutoMode(Harness(), Log(), AskThePerson(Log())), AskThePerson(Log())
    setting = Setting(on=True)
    policies = Policies(setting, auto, ask)

    assert policies.current() is auto
    setting.on = False
    assert policies.current() is ask


def test_keeping_the_choice_does_nothing_else() -> None:
    turn, setting, harness = turning(on=True)

    turn.keep(on=True)

    assert (setting.on, harness.done, len(harness.waiting)) == (True, [], 1)


def test_auto_mode_once_on_frees_what_waits_and_nothing_else() -> None:
    turn, _, harness = turning(on=True)
    turn.keep(on=True)

    assert turn.free() == [Allowed("ses_2", "edit", ("a.txt",))]
    assert harness.done == ["freed"]


def test_auto_mode_once_off_leaves_what_waits_to_the_person() -> None:
    turn, _, harness = turning(on=False)
    turn.keep(on=False)

    assert turn.free() == []
    assert (harness.done, len(harness.waiting)) == ([], 1)


def test_the_tool_servers_restart_as_a_step_of_their_own() -> None:
    """So a restart that fails cannot hide what was freed."""
    turn, _, harness = turning(on=True)
    turn.keep(on=True)

    turn.restart()

    assert harness.done == ["restarted"]

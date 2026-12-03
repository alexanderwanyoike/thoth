"""How a request is answered is one policy: Auto mode allows it at once,
and otherwise the person is asked."""

from __future__ import annotations

from thoth.engine import Reply, ToolRequested
from thoth.permissions import Allowed, Asking, AskThePerson, AutoMode, Policies

REQUEST = ToolRequested("ses_1", "per_1", "shell", ("ls /etc",), "call_1", ("ls *",))


class Engine:
    def __init__(self) -> None:
        self.replies: list[tuple[str, str, Reply, str]] = []

    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        self.replies.append((session, request, answer, message))


class Log:
    def __init__(self) -> None:
        self.lines: list[tuple[str, dict[str, object]]] = []

    def write(self, kind: str, **fields: object) -> None:
        self.lines.append((kind, fields))


def test_auto_mode_allows_a_request_once_and_logs_it() -> None:
    engine, log = Engine(), Log()

    decision = AutoMode(engine, log).request(REQUEST)

    assert decision == Allowed("ses_1", "shell", ("ls /etc",), "call_1")
    assert engine.replies == [("ses_1", "per_1", Reply.ONCE, "")]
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


def test_the_policy_in_force_is_auto_mode_only_while_it_is_turned_on() -> None:
    auto, ask = AutoMode(Engine(), Log()), AskThePerson(Log())
    setting = Setting(on=True)
    policies = Policies(setting, auto, ask)

    assert policies.current() is auto
    setting.on = False
    assert policies.current() is ask

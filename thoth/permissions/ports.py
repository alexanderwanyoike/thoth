"""The Engine ports for saved rules, the requests a session waits on and
answering them, and the log a policy writes to."""

from collections.abc import Mapping
from typing import Protocol

from thoth.admin import Request
from thoth.engine import FormAnswer, FormAsked, ToolRequested
from thoth.permissions.domain import Answer, Decision
from thoth.saved_rules import SavedRule


class AdminCall(Protocol):
    """Sudo's helper, waiting on the Harness for an admin password."""

    def allow(self, password: str) -> None: ...

    def deny(self) -> None: ...

    def refuse(self, error: str, reason: str) -> None:
        """Answer with the D-Bus error ``error``: no card, no password."""
        ...


class SudoSessions(Protocol):
    """The Harness, as admin password requests use it."""

    def running_sudo(self) -> str | None: ...

    def admin_answered(
        self, session: str, request: Request, *, approved: bool
    ) -> None: ...


class SavedRules(Protocol):
    def saved_rules(self) -> list[SavedRule]: ...

    def remove_saved_rule(self, rule: str) -> None: ...


class Requests(Protocol):
    def waiting(self, session: str) -> list[ToolRequested | FormAsked]:
        """What the session still waits on the person for, as it was asked."""
        ...


class Allows(Protocol):
    def allow_once(self, requested: ToolRequested) -> None:
        """Tell the Engine to run it this once."""
        ...

    def allow_waiting(self) -> list[Decision]:
        """Allow, once each, what already waits on a card."""
        ...


class AnswersRequests(Protocol):
    def answer(
        self, session: str, request: str, answer: Answer, reply: str = ""
    ) -> Decision | None:
        """Answer a card; None when nothing is waiting under it."""
        ...


class AnswersForms(Protocol):
    def answer_form(
        self, session: str, form: str, answers: Mapping[str, FormAnswer]
    ) -> str | None: ...


class RestartsTools(Protocol):
    def restart_tools_once_idle(self) -> None: ...


class RequestPolicy(Protocol):
    def request(self, requested: ToolRequested) -> Decision:
        """Answer a request at once, or hold it for the person."""
        ...

    def came_into_force(self) -> list[Decision]:
        """Answer what already waits, now this policy is the one in force."""
        ...


class AutoModeSetting(Protocol):
    def auto_mode(self) -> bool:
        """Whether the person has turned Auto mode on."""
        ...

    def turn(self, *, on: bool) -> None: ...


class Logs(Protocol):
    def write(self, kind: str, **fields: object) -> None: ...

"""The Engine ports for saved rules, the requests a session waits on and
answering them, and the log a policy writes to."""

from typing import Protocol

from thoth.engine import FormAsked, Reply, ToolRequested
from thoth.saved_rules import SavedRule


class SavedRules(Protocol):
    def saved_rules(self) -> list[SavedRule]: ...

    def remove_saved_rule(self, rule: str) -> None: ...


class Requests(Protocol):
    def waiting(self, session: str) -> list[ToolRequested | FormAsked]:
        """What the session still waits on the person for, as it was asked."""
        ...


class Replies(Protocol):
    def reply(self, session: str, request: str, answer: Reply, message: str) -> None:
        """Answer a request at the Engine."""
        ...


class AutoModeSetting(Protocol):
    def auto_mode(self) -> bool:
        """Whether the person has turned Auto mode on."""
        ...


class Logs(Protocol):
    def write(self, kind: str, **fields: object) -> None: ...

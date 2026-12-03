"""The Engine ports for saved rules and the requests a session waits on."""

from typing import Protocol

from thoth.engine import FormAsked, ToolRequested
from thoth.saved_rules import SavedRule


class SavedRules(Protocol):
    def saved_rules(self) -> list[SavedRule]: ...

    def remove_saved_rule(self, rule: str) -> None: ...


class Requests(Protocol):
    def waiting(self, session: str) -> list[ToolRequested | FormAsked]:
        """What the session still waits on the person for, as it was asked."""
        ...

"""The Engine port for the context window, and the ports that hear the
Engine and report what changed."""

from typing import Protocol

from thoth.context import ContextUse
from thoth.conversations.domain import AskingChange, Change
from thoth.engine import Event
from thoth.picker import Reference


class Contexts(Protocol):
    def context_use(self, session: str) -> ContextUse:
        """What fills the session's context window now."""
        ...


class Handles(Protocol):
    def handle(self, event: Event) -> Change | None:
        """What the event means for the Conversations; None for another
        program's session."""
        ...


class Reports(Protocol):
    def report(self, change: Change) -> None: ...


class Asks(Protocol):
    """The Harness, as asking uses it."""

    def ask(self, text: str, references: tuple[Reference, ...] = ()) -> str: ...

    def send_now(self, text: str, references: tuple[Reference, ...] = ()) -> str: ...

    def withdraw(self, message: str) -> None: ...

    def stop(self) -> None: ...


class AskingReports(Protocol):
    def report(self, change: AskingChange) -> None: ...

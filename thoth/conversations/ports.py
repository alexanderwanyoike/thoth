"""The Engine port for the context window, and the ports that hear the
Engine and report what changed."""

from typing import Protocol

from thoth.context import ContextUse
from thoth.engine import Event
from thoth.harness import Decision

#: What a Conversation is told: an Engine event, or the Harness's decision on
#: one.
Change = Event | Decision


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

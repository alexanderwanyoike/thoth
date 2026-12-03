"""What the conversations module needs from the Engine."""

from typing import Protocol

from thoth.context import ContextUse


class Contexts(Protocol):
    def context_use(self, session: str) -> ContextUse:
        """What fills the session's context window now."""
        ...

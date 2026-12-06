from dataclasses import dataclass

from thoth.conversations.domain.conversation import Conversation


@dataclass(frozen=True)
class Opened:
    """The Engine gave a new Conversation its ID, before the first send."""

    conversation: Conversation
    session: str

from dataclasses import dataclass

from thoth.conversations.domain.conversation import Conversation


@dataclass(frozen=True)
class Queued:
    """A message waits in the Engine's inbox until the answer takes it."""

    conversation: Conversation
    message: str
    text: str

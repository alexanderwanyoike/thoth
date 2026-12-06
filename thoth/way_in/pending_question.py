from dataclasses import dataclass

from thoth.conversations import Conversation, Turn


@dataclass(frozen=True)
class PendingQuestion:
    conversation: Conversation
    turn: Turn | None

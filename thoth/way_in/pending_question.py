from dataclasses import dataclass

from thoth.conversations import Conversation, Turn


@dataclass(frozen=True)
class PendingQuestion:
    conversation: Conversation
    turn: Turn | None
    position: int | None = None

    def turns(self) -> tuple[Turn, ...]:
        if self.turn is None:
            return ()
        if self.position is not None and self.position < len(self.conversation.turns):
            current = self.conversation.turns[self.position]
            if current is not self.turn and current.question == self.turn.question:
                return self.turn, current
        return (self.turn,)

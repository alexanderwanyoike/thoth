from dataclasses import dataclass

from thoth.conversations.domain.turn import Turn


@dataclass(frozen=True)
class Sent:
    """A question reached the Engine; the message it was sent as."""

    turn: Turn
    message: str

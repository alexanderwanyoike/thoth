from dataclasses import dataclass

from thoth.conversation import Turn


@dataclass(frozen=True)
class Sent:
    """A question reached the Engine; the message it was sent as."""

    turn: Turn
    message: str

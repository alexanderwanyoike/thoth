from dataclasses import dataclass

from thoth.conversations.domain.turn import Turn
from thoth.engine import Attachment


@dataclass(frozen=True)
class Sent:
    """A question reached the Engine; the message it was sent as, and where
    its pictures are kept now."""

    turn: Turn
    message: str
    attachments: tuple[Attachment, ...] = ()

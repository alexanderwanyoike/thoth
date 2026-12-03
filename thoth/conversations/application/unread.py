from thoth.conversations.domain.unread import becomes_unread
from thoth.conversations.ports import UnreadRecord
from thoth.engine import Event


class Unread:
    """The Conversations with an answer the person has not seen yet."""

    def __init__(self, record: UnreadRecord) -> None:
        self._record = record

    def sessions(self) -> frozenset[str]:
        return self._record.sessions()

    def ended(self, event: Event, *, looking: bool) -> bool:
        """An answer is over; unread unless the person was looking at it.
        True when it became unread."""
        if not becomes_unread(event, looking=looking):
            return False
        self._record.keep(self.sessions() | {event.session})
        return True

    def read(self, session: str) -> None:
        """Opened, or gone from the history: deleted or archived."""
        self._record.keep(self.sessions() - {session})

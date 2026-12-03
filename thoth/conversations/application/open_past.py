from thoth.conversations.application.unread import Unread
from thoth.conversations.ports import Resumes
from thoth.engine import PastTurn


class OpenPast:
    def __init__(self, pasts: Resumes, unread: Unread) -> None:
        self._pasts = pasts
        self._unread = unread

    def open(self, session: str) -> list[PastTurn]:
        """Continue a past Conversation; returns what was said."""
        self._unread.read(session)
        return self._pasts.resume(session)

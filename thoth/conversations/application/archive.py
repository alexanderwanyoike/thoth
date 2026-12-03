from thoth.conversations.application.unread import Unread
from thoth.conversations.ports import Archives


class Archive:
    def __init__(self, pasts: Archives, unread: Unread) -> None:
        self._pasts = pasts
        self._unread = unread

    def archive(self, session: str) -> None:
        self._pasts.archive(session)
        self._unread.read(session)

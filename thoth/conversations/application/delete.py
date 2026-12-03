from thoth.conversations.application.unread import Unread
from thoth.conversations.ports import Deletes


class Delete:
    def __init__(self, pasts: Deletes, unread: Unread) -> None:
        self._pasts = pasts
        self._unread = unread

    def delete(self, session: str) -> None:
        self._pasts.delete(session)
        self._unread.read(session)

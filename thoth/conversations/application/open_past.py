from thoth.conversations.ports import Reads, Resumes
from thoth.engine import PastTurn


class OpenPast:
    def __init__(self, pasts: Resumes, unread: Reads) -> None:
        self._pasts = pasts
        self._unread = unread

    def open(self, session: str) -> list[PastTurn]:
        self._unread.read(session)
        return self._pasts.resume(session)

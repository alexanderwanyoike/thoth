from thoth.conversations.ports import Deletes, Reads


class Delete:
    def __init__(self, pasts: Deletes, unread: Reads) -> None:
        self._pasts = pasts
        self._unread = unread

    def delete(self, session: str) -> None:
        self._pasts.delete(session)
        self._unread.read(session)

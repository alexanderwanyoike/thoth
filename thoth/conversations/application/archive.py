from thoth.conversations.ports import Archives, Reads


class Archive:
    def __init__(self, pasts: Archives, unread: Reads) -> None:
        self._pasts = pasts
        self._unread = unread

    def archive(self, session: str) -> None:
        self._pasts.archive(session)
        self._unread.read(session)

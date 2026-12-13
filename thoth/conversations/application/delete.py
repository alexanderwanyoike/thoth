from thoth.conversations.ports import Deletes, ForgetsAttachments, Reads


class Delete:
    def __init__(
        self, pasts: Deletes, unread: Reads, attachments: ForgetsAttachments
    ) -> None:
        self._pasts = pasts
        self._unread = unread
        self._attachments = attachments

    def delete(self, session: str) -> None:
        self._pasts.delete(session)
        self._unread.read(session)
        self._attachments.forget(session)

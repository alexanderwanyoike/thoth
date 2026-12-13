from pathlib import Path

from thoth.conversations.domain import NOT_ATTACHABLE, NoKeptCopy, media_type_of
from thoth.conversations.ports import AttachmentStore
from thoth.engine import Attachment


class KeepAttachment:
    """Keep an image or a video the person attached to a question."""

    def __init__(self, store: AttachmentStore) -> None:
        self._store = store

    def keep(self, source: Path, name: str) -> Attachment:
        if not source.is_absolute():
            raise ValueError("Attach a file by its full path")
        media_type = media_type_of(self._store.head(source))
        if media_type is None:
            raise ValueError(NOT_ATTACHABLE)
        return self._store.keep(source, media_type, name)

    def kept_copy(self, sent: Attachment, session: str | None = None) -> Attachment:
        """The store's own copy of an attachment a question names, found by
        its id alone."""
        kept = self._store.find(sent.id, sent.name, session)
        if kept is None:
            raise NoKeptCopy(f"Attach {sent.name} again: Thoth has no copy of it")
        return kept

    def sent(
        self, session: str, message: str, attached: tuple[Attachment, ...]
    ) -> tuple[Attachment, ...]:
        return self._store.sent(session, message, attached)

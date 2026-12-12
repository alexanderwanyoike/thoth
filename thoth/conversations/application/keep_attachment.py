from pathlib import Path

from thoth.conversations.domain import Attachment, media_type_of
from thoth.conversations.ports import AttachmentStore


class KeepAttachment:
    """Keep an image or a video the person attached to a question."""

    def __init__(self, store: AttachmentStore) -> None:
        self._store = store

    def keep(self, source: Path, name: str) -> Attachment:
        media_type = media_type_of(self._store.head(source))
        if media_type is None:
            raise ValueError("Thoth can attach images and videos only")
        return self._store.keep(source, media_type, name)

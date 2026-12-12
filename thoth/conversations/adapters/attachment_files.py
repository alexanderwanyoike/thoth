from pathlib import Path
from uuid import uuid4

from osiris.platform import FileSystem

from thoth.conversations.domain import Attachment

#: Relative to the home: the person's attached images and videos.
ATTACHMENTS = Path(".local/share/osiris/harness/attachments")
#: Enough bytes for every kind Thoth reads; see media_type_of.
_HEAD = 16


class AttachmentFiles:
    """The attached files, kept as copies under the home's Thoth data.

    A file is read here, not through the file system port, which reads text
    only."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._unsent = home / ATTACHMENTS / "unsent"

    def head(self, source: Path) -> bytes:
        with source.open("rb") as file:
            return file.read(_HEAD)

    def keep(self, source: Path, media_type: str, name: str) -> Attachment:
        id_ = uuid4().hex
        path = self._unsent / id_
        self._files.make_directory(self._unsent)
        self._files.copy(source, path)
        return Attachment(id_, media_type, name, path, path.stat().st_size)

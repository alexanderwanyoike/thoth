import json
import os
import re
import stat
import threading
from pathlib import Path
from uuid import uuid4

from osiris.platform import FileSystem

from thoth.conversations.domain import NOT_ATTACHABLE, media_type_of
from thoth.engine import Attachment

#: Relative to the home: the person's attached images and videos.
ATTACHMENTS = Path(".local/share/osiris/harness/attachments")
#: How long a copy that was never sent is kept, in seconds: past any composer
#: draft the person could still send.
_UNSENT_FOR = 24 * 60 * 60
#: Enough bytes for every kind Thoth reads; see media_type_of.
_HEAD = 16
#: The ids keep gives: uuid4 hex, so an id can never name another path.
_ID = re.compile(r"[0-9a-f]{32}")
#: A session id that names one folder of its own under the store.
_SESSION = re.compile(r"[0-9A-Za-z][0-9A-Za-z_-]*")
#: In a Conversation's folder: which message had which attachments.
_RECORD = "sent.json"


class AttachmentFiles:
    """The attached files, kept as copies under the home's Thoth data.

    A file is read here, not through the file system port, which reads text
    only."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._store = home / ATTACHMENTS
        self._unsent = self._store / "unsent"
        #: Asking and queueing send from their own threads; one record write
        #: at a time keeps each message.
        self._recording = threading.Lock()

    def head(self, source: Path) -> bytes:
        # Not blocking, so a pipe or a device is refused rather than waited on.
        descriptor = os.open(source, os.O_RDONLY | os.O_NONBLOCK)
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise ValueError(NOT_ATTACHABLE)
            return os.read(descriptor, _HEAD)
        finally:
            os.close(descriptor)

    def keep(self, source: Path, mime: str, name: str) -> Attachment:
        id_ = uuid4().hex
        path = self._unsent / id_
        self._files.make_directory(self._unsent)
        self._files.copy(source, path)
        return Attachment(id_, mime, name, path, path.stat().st_size)

    def find(self, id_: str, name: str) -> Attachment | None:
        if not _ID.fullmatch(id_):
            return None
        path = self._unsent / id_
        try:
            # One descriptor, never through a link: what is checked is what
            # is read.
            descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        except OSError:
            return None
        try:
            status = os.fstat(descriptor)
            regular = stat.S_ISREG(status.st_mode)
            mime = media_type_of(os.read(descriptor, _HEAD)) if regular else None
        except OSError:
            mime = None
        finally:
            os.close(descriptor)
        if mime is None:
            return None
        return Attachment(id_, mime, name, path, status.st_size)

    def sent(
        self, session: str, message: str, attached: tuple[Attachment, ...]
    ) -> None:
        folder = self._folder_of(session)
        if folder is None:
            return
        self._files.make_directory(folder)
        for each in attached:
            self._files.copy(each.path, folder / each.id)
            self._files.remove(each.path)
        with self._recording:
            record = self._record(folder)
            record["messages"][message] = [
                {"id": each.id, "mime": each.mime, "name": each.name, "size": each.size}
                for each in attached
            ]
            self._files.write(folder / _RECORD, json.dumps(record, indent=2))

    def forget(self, session: str) -> None:
        folder = self._folder_of(session)
        if folder is not None and self._files.exists(folder):
            self._files.remove_tree(folder)

    def _folder_of(self, session: str) -> Path | None:
        """A Conversation's own folder, or None for a session id that could
        name another."""
        if not _SESSION.fullmatch(session) or session == self._unsent.name:
            return None
        return self._store / session

    def _record(self, folder: Path) -> dict[str, dict[str, object]]:
        path = folder / _RECORD
        if not self._files.exists(path):
            return {"messages": {}}
        kept = json.loads(self._files.read(path))
        if not isinstance(kept, dict) or not isinstance(kept.get("messages"), dict):
            return {"messages": {}}
        return kept

    def forget_old_unsent(self, now: float) -> None:
        if not self._files.exists(self._unsent):
            return
        for path in self._files.list_directory(self._unsent):
            # Only regular files are copies this store wrote; a link or a
            # folder here is left alone rather than stop the service starting.
            status = path.lstat()
            if stat.S_ISREG(status.st_mode) and status.st_mtime < now - _UNSENT_FOR:
                self._files.remove(path)

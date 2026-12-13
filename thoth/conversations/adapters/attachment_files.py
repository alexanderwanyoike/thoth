import json
import os
import re
import stat
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from osiris.platform import FileSystem

from thoth.conversations.domain import NOT_ATTACHABLE, media_type_of
from thoth.engine import Attachment, ToolPicture

#: Relative to the home: the person's attached images and videos.
ATTACHMENTS = Path(".local/share/osiris/harness/attachments")
#: How long a copy that was never sent is kept, in seconds: past any composer
#: draft the person could still send.
_UNSENT_FOR = 24 * 60 * 60
#: Enough bytes for every kind Thoth reads; see media_type_of.
_HEAD = 16
#: The largest picture the window draws.
_SHOWN_MAX = 64 * 1024 * 1024
#: The ids keep gives: uuid4 hex, so an id can never name another path.
_ID = re.compile(r"[0-9a-f]{32}")
#: The longest name of one entry on the file systems a home is on, in bytes.
_NAME_MAX = 255
#: In a Conversation's folder: one record a message of what it was sent with.
_RECORDS = "sent"
#: In a Conversation's folder: the pictures its tools gave back.
_SHOWN = "shown"
#: Far more than a record of any question's pictures, in bytes.
_RECORD_MAX = 64 * 1024


class AttachmentFiles:
    """The attached files, kept as copies under the home's Thoth data.

    A file is read here, not through the file system port, which reads text
    only."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._store = home / ATTACHMENTS
        self._unsent = self._store / "unsent"
        #: Apart from the unsent copies, so no session id can name them, even
        #: on a file system that folds case.
        self._sessions = self._store / "sessions"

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

    def find(self, id_: str, name: str, session: str | None) -> Attachment | None:
        if not _ID.fullmatch(id_):
            return None
        folder = self._folder_of(session) if session is not None else None
        for place in (self._unsent, folder):
            if place is not None and (found := self._kept_in(place, id_, name)):
                return found
        return None

    @staticmethod
    def _kept_in(folder: Path, id_: str, name: str) -> Attachment | None:
        path = folder / id_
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
    ) -> tuple[Attachment, ...]:
        folder = self._folder_of(session)
        if folder is None or not (
            _named_alone(message) and _named_alone(f"{message}.json")
        ):
            return attached
        once = tuple({each.id: each for each in attached}.values())
        # A question tried again names copies already kept here.
        unsent = tuple(each for each in once if each.path != folder / each.id)
        self._files.make_directory(folder / _RECORDS)
        # Every copy kept and recorded before any unsent one goes: a failure
        # leaves the question able to be sent again.
        for each in unsent:
            self._files.copy(each.path, folder / each.id)
        record = [
            {"id": each.id, "mime": each.mime, "name": each.name, "size": each.size}
            for each in once
        ]
        self._files.write(folder / _RECORDS / f"{message}.json", json.dumps(record))
        for each in unsent:
            self._files.remove(each.path)
        return tuple(replace(each, path=folder / each.id) for each in once)

    def sent_in(self, session: str) -> dict[str, tuple[Attachment, ...]]:
        folder = self._folder_of(session)
        if folder is None or not self._files.exists(folder / _RECORDS):
            return {}
        return {
            path.stem: _recorded(folder, self._entries(path))
            for path in self._files.list_directory(folder / _RECORDS)
            if path.suffix == ".json"
        }

    @staticmethod
    def _entries(record: Path) -> object:
        """What a record lists, or None for one this store could not have
        written: not a regular file, larger than any it writes, or not JSON."""
        try:
            descriptor = os.open(record, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        except OSError:
            return None
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                return None
            text = os.read(descriptor, _RECORD_MAX + 1)
            if len(text) > _RECORD_MAX:
                return None
            return json.loads(text)
        except OSError, ValueError, RecursionError:
            return None
        finally:
            os.close(descriptor)

    def keep_shown(
        self, session: str, call: str, place: int, picture: ToolPicture
    ) -> Attachment | None:
        folder = self._folder_of(session)
        id_ = f"{call}-{place}"
        kind = media_type_of(picture.data[:_HEAD]) or ""
        if folder is None or not _named_alone(id_) or not kind.startswith("image/"):
            return None
        if len(picture.data) > _SHOWN_MAX:
            return None
        path = folder / _SHOWN / id_
        try:
            self._files.make_directory(path.parent)
            _written(path, picture.data)
        except OSError:
            # The answer goes on without it; the Engine's stream must not stop.
            return None
        return Attachment(id_, kind, picture.name, path, len(picture.data))

    def forget(self, session: str) -> None:
        folder = self._folder_of(session)
        if folder is not None and self._files.exists(folder):
            self._files.remove_tree(folder)

    def _folder_of(self, session: str) -> Path | None:
        """A Conversation's own folder, or None for a session id that could
        name another."""
        if not _named_alone(session):
            return None
        return self._sessions / session

    def forget_old_unsent(self, now: float) -> None:
        if not self._files.exists(self._unsent):
            return
        for path in self._files.list_directory(self._unsent):
            # Only regular files are copies this store wrote; a link or a
            # folder here is left alone rather than stop the service starting.
            status = path.lstat()
            if stat.S_ISREG(status.st_mode) and status.st_mtime < now - _UNSENT_FOR:
                self._files.remove(path)


def _named_alone(name: str) -> bool:
    """Whether ``name`` names one entry of its own in a folder. Engines
    choose their ids, and ACP allows any string."""
    try:
        encoded = os.fsencode(name)
    except UnicodeEncodeError:
        return False
    return (
        0 < len(encoded) <= _NAME_MAX
        and b"/" not in encoded
        and b"\x00" not in encoded
        and name not in {".", ".."}
    )


def _recorded(folder: Path, entries: object) -> tuple[Attachment, ...]:
    """The attachments a record lists, leaving out any entry that is not one
    this store wrote."""
    if not isinstance(entries, list):
        return ()
    return tuple(
        Attachment(
            each["id"], each["mime"], each["name"], folder / each["id"], each["size"]
        )
        for each in entries
        if _written_here(each)
    )


def _written_here(entry: object) -> bool:
    return (
        isinstance(entry, dict)
        and isinstance(entry.get("id"), str)
        and bool(_ID.fullmatch(entry["id"]))
        and isinstance(entry.get("mime"), str)
        and isinstance(entry.get("name"), str)
        and isinstance(entry.get("size"), int)
    )


def _written(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path``, but never through a link there. A part
    left by a failed write is named by nothing, and goes with its folder."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags, 0o600), "wb") as file:
        file.write(data)

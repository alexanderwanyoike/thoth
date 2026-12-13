"""The Engine port for the context window, the ports that hear the Engine
and report what changed, the history, and the record of unread
Conversations."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Protocol

from thoth.context import ContextUse
from thoth.conversations.domain import (
    AskingChange,
    Change,
    Notice,
    SavedProjects,
)
from thoth.engine import Attachment, Event, Past, PastTurn, Question, ToolPicture
from thoth.log import Change as ProgramChange
from thoth.picker import Reference
from thoth.proposals import Proposal


class Contexts(Protocol):
    def context_use(self, session: str) -> ContextUse:
        """What fills the session's context window now."""
        ...


class Handles(Protocol):
    def handle(self, event: Event) -> Change | None:
        """What the event means for the Conversations; None for another
        program's session."""
        ...

    def restore_waiting(self, event: Event) -> Change | None: ...


class Reports(Protocol):
    def report(self, change: Change) -> None: ...


class Picks(Protocol):
    def unpicked(
        self, references: tuple[Reference, ...], folder: Path | None
    ) -> Reference | None:
        """The first reference @ does not offer in ``folder``, if any."""
        ...


class Asks(Protocol):
    """The Harness, as asking uses it."""

    def known_folder(self, session: str) -> Path | None:
        """Where the Harness follows a Conversation, which moves into the
        Program it makes."""
        ...

    def ask(
        self,
        session: str | None,
        question: Question,
        *,
        directory: Path | None = None,
        opened: Callable[[str], None] | None = None,
    ) -> tuple[str, str]: ...

    def send_now(self, session: str, question: Question) -> str: ...

    def withdraw(self, session: str, message: str) -> None: ...

    def stop(self, session: str | None) -> None: ...

    def as_stills(self, attachment: Attachment) -> bool:
        """Whether the Engine takes ``attachment`` only as stills."""
        ...


class PastConversations(Protocol):
    """The Harness, as the history uses it."""

    def conversations(self) -> list[Past]: ...

    def move(self, session: str, folder: Path) -> None: ...


class Archives(Protocol):
    def archive(self, session: str) -> None: ...


class Deletes(Protocol):
    def delete(self, session: str) -> None: ...


class ForgetsAttachments(Protocol):
    def forget(self, session: str) -> None:
        """Remove the pictures and videos sent in a deleted Conversation."""
        ...


class Resumes(Protocol):
    def resume(self, session: str) -> list[PastTurn]: ...


class WorkedOn(Protocol):
    def programs_worked_on(self) -> list[tuple[str, str]]:
        """Each session that changed a Program, and the first Program it
        changed."""
        ...


class UnreadRecord(Protocol):
    """Where the unread Conversations are kept between runs."""

    def sessions(self) -> frozenset[str]: ...

    def keep(self, sessions: frozenset[str]) -> None: ...


class ProjectsRead(Protocol):
    def read(self) -> SavedProjects: ...


class ProjectRepository(ProjectsRead, Protocol):
    """Where the Projects the person created are kept between runs."""

    def keep(self, projects: SavedProjects) -> None: ...


class AskingReports(Protocol):
    def report(self, change: AskingChange) -> None: ...


class Logs(Protocol):
    """The Thoth log, as the logged Engine writes to it."""

    def write(self, kind: str, **fields: object) -> None: ...

    def forget(self, session: str) -> None:
        """Erase everything logged for a deleted Conversation."""
        ...


class ProgramHistory(Protocol):
    def commits_since(self, name: str, since: datetime) -> list[tuple[str, str]]: ...

    def label(self, name: str) -> str: ...


class CreditLog(Protocol):
    def asked_at(self, session: str) -> datetime | None: ...

    def changes_by_question(self, session: str) -> list[list[ProgramChange]]: ...

    def write(self, kind: str, **fields: object) -> None: ...


class AnswerLog(CreditLog, Protocol):
    def ran_by_question(self, session: str) -> list[list[str]]: ...

    def proposals_by_question(self, session: str) -> list[list[Proposal]]: ...


class AnswerFolders(Protocol):
    def folder_of(self, session: str) -> Path: ...

    def worked_on(self, session: str, folder: Path) -> None: ...


class Work(Protocol):
    def __call__[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None: ...


class Notices(Protocol):
    def send(self, session: str, notice: Notice) -> None: ...

    def withdraw(self, session: str) -> None: ...


class Reads(Protocol):
    def read(self, session: str) -> None: ...


class HistoryRecords(Protocol):
    def tokens_spent(self, session: str) -> int: ...

    def changes_by_question(self, session: str) -> list[list[ProgramChange]]: ...

    def proposals_by_question(self, session: str) -> list[list[Proposal]]: ...


class SentAttachments(Protocol):
    def sent_in(self, session: str) -> dict[str, tuple[Attachment, ...]]:
        """What each message of a Conversation was sent with."""
        ...


class MainLoopCall(Protocol):
    def __call__[T](self, work: Callable[[], T]) -> T: ...


class KeptCopies(Protocol):
    def kept_copy(self, sent: Attachment, session: str | None) -> Attachment:
        """Thoth's own copy of an attachment a question names, unsent or sent
        before in ``session``; NoKeptCopy says why there is none."""
        ...

    def sent(
        self, session: str, message: str, attached: tuple[Attachment, ...]
    ) -> tuple[Attachment, ...]:
        """Keep a sent message's attachments with its Conversation, and give
        back where each now is."""
        ...


class AttachmentStore(Protocol):
    def head(self, source: Path) -> bytes:
        """The first bytes of a file the person attached, enough to know its
        kind."""
        ...

    def keep(self, source: Path, mime: str, name: str) -> Attachment:
        """Copy the file into Thoth's own data, as a new attachment."""
        ...

    def find(self, id_: str, name: str, session: str | None) -> Attachment | None:
        """The copy kept under ``id_``, unsent or sent in ``session``, or None
        for an id this store did not give."""
        ...

    def sent(
        self, session: str, message: str, attached: tuple[Attachment, ...]
    ) -> tuple[Attachment, ...]:
        """Move a sent message's copies to its Conversation, with a record of
        which message had them, and give back where each now is."""
        ...


class ShownPictures(Protocol):
    def keep_shown(
        self, session: str, call: str, place: int, picture: ToolPicture
    ) -> Attachment | None:
        """Keep a picture a tool gave back, in its Conversation's own folder;
        None for a session or call that would name another folder."""
        ...


class Downloads(Protocol):
    def fetched(self, address: str) -> Path:
        """The kept copy of a picture or a video at an https address."""
        ...


class PictureSites(Protocol):
    """The sites the person allowed answers to show pictures from."""

    def allowed(self) -> frozenset[str]: ...

    def allow(self, site: str) -> None: ...

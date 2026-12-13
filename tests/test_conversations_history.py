"""Loading the history, opening a past Conversation, archiving and deleting
are use cases in the conversations module, with a fake Engine and an
in-memory unread record."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from osiris.platform import FakeFileSystem

from thoth.conversations import (
    Archive,
    ConversationNotices,
    Delete,
    HistoryRead,
    LiveConversations,
    LoadHistory,
    OpenPast,
    SavedProjects,
    ScreenPresence,
    Unread,
)
from thoth.engine import Past, PastTurn

HOME = Path("/home/tester")
TIMER = HOME / "Code" / "timer"
NO_PROJECTS = SimpleNamespace(read=SavedProjects)


class Engine:
    def __init__(self, *pasts: Past) -> None:
        self.pasts = list(pasts)
        self.read = 0
        self.resumed = ""
        self.archived: list[str] = []
        self.deleted: list[str] = []

    def conversations(self) -> list[Past]:
        self.read += 1
        return list(self.pasts)

    def resume(self, session: str) -> list[PastTurn]:
        self.resumed = session
        return [PastTurn("Make a timer", "Made it.", None)]

    def archive(self, session: str) -> None:
        self.archived.append(session)

    def delete(self, session: str) -> None:
        self.deleted.append(session)

    def move(self, session: str, folder: Path) -> None:
        self.pasts = [
            Past(p.session, p.title, folder, p.updated) if p.session == session else p
            for p in self.pasts
        ]


class Kept:
    def __init__(self, *sessions: str) -> None:
        self.kept = frozenset(sessions)

    def sessions(self) -> frozenset[str]:
        return self.kept

    def keep(self, sessions: frozenset[str]) -> None:
        self.kept = sessions


class Log:
    def __init__(self, *worked_on: tuple[str, str]) -> None:
        self.worked_on = list(worked_on)

    def programs_worked_on(self) -> list[tuple[str, str]]:
        return self.worked_on


def test_a_conversation_that_made_a_program_moves_into_its_project() -> None:
    files = FakeFileSystem()
    files.make_directory(TIMER)
    engine = Engine(Past("ses_1", "Make a timer", HOME, 10))

    read = LoadHistory(
        engine, Log(("ses_1", "timer")), files.exists, HOME, NO_PROJECTS
    ).load()

    assert read == HistoryRead(
        [Past("ses_1", "Make a timer", TIMER, 10)], frozenset({"ses_1"})
    )


def test_with_nothing_to_move_the_history_is_read_once() -> None:
    """Reading the history asks the Engine over HTTP."""
    engine = Engine(Past("ses_1", "Make a theme", HOME, 10))

    read = LoadHistory(engine, Log(), FakeFileSystem().exists, HOME, NO_PROJECTS).load()

    assert read == HistoryRead([Past("ses_1", "Make a theme", HOME, 10)], frozenset())
    assert engine.read == 1


def test_the_history_carries_the_projects_the_person_created() -> None:
    """So the sidebar draws its Projects and Conversations from one read."""
    saved = SavedProjects().created("Timer", TIMER, "2026-12-12T10:00:00+00:00")

    read = LoadHistory(
        Engine(),
        Log(),
        FakeFileSystem().exists,
        HOME,
        SimpleNamespace(read=lambda: saved),
    ).load()

    assert read.projects == saved


def test_opening_a_past_conversation_resumes_it_and_marks_it_read() -> None:
    engine, record = Engine(), Kept("ses_1", "ses_2")

    turns = OpenPast(engine, Unread(record)).open("ses_1")

    assert turns == [PastTurn("Make a timer", "Made it.", None)]
    assert engine.resumed == "ses_1"
    assert record.kept == frozenset({"ses_2"})


def test_archiving_a_conversation_takes_it_from_the_history_and_marks_it_read() -> None:
    engine, record = Engine(), Kept("ses_1")

    Archive(engine, Unread(record)).archive("ses_1")

    assert engine.archived == ["ses_1"]
    assert record.kept == frozenset()


class Attachments:
    def __init__(self) -> None:
        self.forgotten: list[str] = []

    def forget(self, session: str) -> None:
        self.forgotten.append(session)


def test_deleting_a_conversation_erases_it_and_marks_it_read() -> None:
    engine, record = Engine(), Kept("ses_1")

    Delete(engine, Unread(record), Attachments()).delete("ses_1")

    assert engine.deleted == ["ses_1"]
    assert record.kept == frozenset()


def test_deleting_a_conversation_removes_the_pictures_sent_in_it() -> None:
    """The person deleted it; its pictures must not stay behind. Archive
    keeps them, as the Conversation can come back."""
    attachments = Attachments()

    Archive(Engine(), Unread(Kept())).archive("ses_1")
    Delete(Engine(), Unread(Kept()), attachments).delete("ses_2")

    assert attachments.forgotten == ["ses_2"]


def test_opening_archiving_or_deleting_withdraws_the_desktop_notice() -> None:
    engine, record = Engine(), Kept("ses_1", "ses_2", "ses_3")
    withdrawn: list[str] = []
    notices = ConversationNotices(
        LiveConversations(),
        ScreenPresence(),
        Unread(record),
        SimpleNamespace(withdraw=withdrawn.append),
    )
    OpenPast(engine, notices).open("ses_1")
    Archive(engine, notices).archive("ses_2")
    Delete(engine, notices, Attachments()).delete("ses_3")
    assert withdrawn == ["ses_1", "ses_2", "ses_3"]
    assert record.kept == frozenset()

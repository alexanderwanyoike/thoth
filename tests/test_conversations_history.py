"""Loading the history, opening a past Conversation, archiving and deleting
are use cases in the conversations module, with a fake Engine and an
in-memory unread record."""

from __future__ import annotations

from pathlib import Path

from osiris.platform import FakeFileSystem

from thoth.conversations import HistoryRead, LoadHistory
from thoth.engine import Past

HOME = Path("/home/tester")
TIMER = HOME / "Code" / "timer"


class Engine:
    def __init__(self, *pasts: Past) -> None:
        self.pasts = list(pasts)
        self.read = 0

    def conversations(self) -> list[Past]:
        self.read += 1
        return list(self.pasts)

    def move(self, session: str, folder: Path) -> None:
        self.pasts = [
            Past(p.session, p.title, folder, p.updated) if p.session == session else p
            for p in self.pasts
        ]


class Log:
    def __init__(self, *worked_on: tuple[str, str]) -> None:
        self.worked_on = list(worked_on)

    def programs_worked_on(self) -> list[tuple[str, str]]:
        return self.worked_on


def test_a_conversation_that_made_a_program_moves_into_its_project() -> None:
    files = FakeFileSystem()
    files.make_directory(TIMER)
    engine = Engine(Past("ses_1", "Make a timer", HOME, 10))

    read = LoadHistory(engine, Log(("ses_1", "timer")), files, HOME).load()

    assert read == HistoryRead(
        [Past("ses_1", "Make a timer", TIMER, 10)], frozenset({"ses_1"})
    )


def test_with_nothing_to_move_the_history_is_read_once() -> None:
    """Reading the history asks the Engine over HTTP."""
    engine = Engine(Past("ses_1", "Make a theme", HOME, 10))

    read = LoadHistory(engine, Log(), FakeFileSystem(), HOME).load()

    assert read == HistoryRead([Past("ses_1", "Make a theme", HOME, 10)], frozenset())
    assert engine.read == 1

"""Which Conversations have an answer the person has not seen yet, kept
through a repository port so the rule is tested without files."""

from __future__ import annotations

import threading

from thoth.conversations import Unread
from thoth.engine import Failed, Finished, Stopped


class Kept:
    def __init__(self) -> None:
        self.kept: frozenset[str] = frozenset()

    def sessions(self) -> frozenset[str]:
        return self.kept

    def keep(self, sessions: frozenset[str]) -> None:
        self.kept = sessions


def test_an_answer_ending_while_the_person_is_not_looking_leaves_it_unread() -> None:
    record = Kept()

    assert Unread(record).ended(Finished("ses_1"), looking=False)

    assert record.kept == frozenset({"ses_1"})


def test_an_answer_the_person_watched_end_is_read() -> None:
    record = Kept()

    assert not Unread(record).ended(Finished("ses_1"), looking=True)

    assert record.kept == frozenset()


def test_an_answer_the_person_stopped_is_not_unread() -> None:
    """They stopped it themselves, so there is nothing new to tell them."""
    record = Kept()

    assert not Unread(record).ended(Stopped("ses_1"), looking=False)

    assert record.kept == frozenset()


def test_an_answer_that_failed_while_the_person_was_away_is_unread() -> None:
    """They need to know it did not finish as much as that it did."""
    record = Kept()

    assert Unread(record).ended(Failed("ses_1", "refused"), looking=False)

    assert Unread(record).sessions() == frozenset({"ses_1"})


def test_opening_a_conversation_marks_it_read() -> None:
    record = Kept()
    record.kept = frozenset({"ses_1", "ses_2"})

    Unread(record).read("ses_1")

    assert record.kept == frozenset({"ses_2"})


class Slow(Kept):
    """Holds its first read open until told to go on, as a file read can be
    when another thread marks a Conversation at the same time."""

    def __init__(self, *sessions: str) -> None:
        super().__init__()
        self.kept = frozenset(sessions)
        self.reading = threading.Event()
        self.go_on = threading.Event()
        self.wrote = threading.Event()
        self._first = True

    def sessions(self) -> frozenset[str]:
        kept = self.kept
        if self._first:
            self._first = False
            self.reading.set()
            self.go_on.wait(timeout=2)
        return kept

    def keep(self, sessions: frozenset[str]) -> None:
        super().keep(sessions)
        self.wrote.set()


def test_marking_read_on_a_job_loses_no_answer_that_ends_meanwhile() -> None:
    """Opening, archiving and deleting mark read off the main loop, while an
    answer can end on it."""
    record = Slow("ses_1")
    unread = Unread(record)
    reading = threading.Thread(target=unread.read, args=("ses_1",))
    reading.start()
    record.reading.wait(timeout=2)

    ending = threading.Thread(
        target=unread.ended, args=(Finished("ses_2"),), kwargs={"looking": False}
    )
    ending.start()
    # Unguarded, the ending writes now; guarded, it waits out this timeout.
    record.wrote.wait(timeout=0.5)
    record.go_on.set()
    reading.join(timeout=2)
    ending.join(timeout=2)

    assert record.kept == frozenset({"ses_2"})

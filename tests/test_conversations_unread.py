"""Which Conversations have an answer the person has not seen yet, kept
through a repository port so the rule is tested without files."""

from __future__ import annotations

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

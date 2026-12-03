"""What the window says about a question's changes and about going back,
decided without GTK."""

from __future__ import annotations

from thoth.ui.changes_presenter import changes_note, questions_dropped, went_back_note

from thoth.conversation import Conversation
from thoth.programs import BackOutcome, ChangesRead, WentBack


def test_changes_that_can_be_shown_need_no_note() -> None:
    assert changes_note(ChangesRead(files=(object(),), gone=(), replaced=False)) is None


def test_a_program_that_is_gone_is_named_once() -> None:
    read = ChangesRead(files=(), gone=("timer", "timer"), replaced=False)

    assert changes_note(read) == (
        "timer is gone, so what this question changed in it cannot be shown."
    )


def test_changes_rewritten_later_cannot_be_shown() -> None:
    read = ChangesRead(files=(), gone=(), replaced=True)

    assert changes_note(read) == (
        "What this question changed was rewritten later, so it cannot be shown."
    )


def test_going_back_says_why_it_could_not() -> None:
    assert went_back_note(WentBack(BackOutcome.FAILED, error="HTTP 500: no")) == (
        "Osiris could not go back: HTTP 500: no"
    )
    assert went_back_note(WentBack(BackOutcome.STILL_ANSWERING)) == (
        "Osiris is still answering; go back once it is done."
    )
    assert went_back_note(WentBack(BackOutcome.NOT_RESTORABLE)) == (
        "Nothing went back: this folder is not a git repository, so its files "
        "cannot be put back."
    )
    assert went_back_note(WentBack(BackOutcome.WENT_BACK, past=[])) is None


def test_going_back_drops_the_question_and_those_after_it() -> None:
    conversation = Conversation()
    first = conversation.asked("make it calm")
    conversation.asked("and darker")

    assert questions_dropped(conversation.turns, first) == 2


def test_a_question_that_reads_like_another_is_found_by_identity() -> None:
    conversation = Conversation()
    conversation.asked("again")
    second = conversation.asked("again")

    assert questions_dropped(conversation.turns, second) == 1

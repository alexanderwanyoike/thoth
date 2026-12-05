"""What the window says about a question's changes and about going back,
decided without GTK."""

from __future__ import annotations

from thoth.conversations import Conversation
from thoth.engine import FileChange
from thoth.programs import BackOutcome, ChangesRead, WentBack
from thoth.ui.changes_presenter import (
    GoingBackView,
    changes_note,
    going_back_view,
    questions_dropped,
    went_back_note,
)


def test_changes_that_can_be_shown_need_no_note() -> None:
    shown = FileChange("timer/main.py", "modified", 1, 1, "")

    assert changes_note(ChangesRead(files=(shown,), gone=(), replaced=False)) is None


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


def asked(*questions: str) -> Conversation:
    conversation = Conversation()
    for question in questions:
        conversation.asked(question)
    return conversation


def test_going_back_to_edit_says_what_will_be_lost() -> None:
    conversation = asked("a", "b", "c")

    view = going_back_view(conversation.turns, conversation.turns[2], again=False)

    assert view == GoingBackView(
        heading="Edit this question?",
        lost=(
            "This question and its answer leave the Conversation, and the files "
            "they changed in this Project go back to how they were."
        ),
        confirm="Go back and edit",
    )


def test_trying_again_names_the_questions_after_it() -> None:
    conversation = asked("a", "b", "c")

    one = going_back_view(conversation.turns, conversation.turns[1], again=True)
    two = going_back_view(conversation.turns, conversation.turns[0], again=True)

    assert one.heading == "Try this question again?"
    assert one.confirm == "Go back and try again"
    assert one.lost.startswith(
        "This question and the one after it, with their answers,"
    )
    assert two.lost.startswith("This question and the 2 after it, with their answers,")

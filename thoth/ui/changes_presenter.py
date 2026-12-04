"""What the window says about a question's changes and about going back,
decided without GTK."""

from collections.abc import Sequence
from dataclasses import dataclass

from thoth.conversations import Turn
from thoth.programs import BackOutcome, ChangesRead, WentBack

_WHY_NOT_BACK = {
    BackOutcome.STILL_ANSWERING: "Osiris is still answering; go back once it is done.",
    BackOutcome.NOT_RESTORABLE: (
        "Nothing went back: this folder is not a git repository, so its files "
        "cannot be put back."
    ),
}


def changes_note(read: ChangesRead) -> str | None:
    """Why a question's changes cannot be shown; nothing when they can."""
    if read.files:
        return None
    if read.gone:
        return (
            f"{', '.join(dict.fromkeys(read.gone))} is gone, so what this question "
            "changed in it cannot be shown."
        )
    if read.replaced:
        return "What this question changed was rewritten later, so it cannot be shown."
    return None


def went_back_note(went: WentBack) -> str | None:
    """Why going back did not happen; nothing when it did."""
    if went.outcome is BackOutcome.WENT_BACK:
        return None
    if went.outcome is BackOutcome.FAILED:
        return f"Osiris could not go back: {went.error}"
    return _WHY_NOT_BACK[went.outcome]


def questions_dropped(turns: Sequence[Turn], turn: Turn) -> int:
    """The question and those after it, found by identity, as two questions
    may read the same."""
    place = next((i for i, t in enumerate(turns) if t is turn), len(turns) - 1)
    return len(turns) - place


@dataclass(frozen=True)
class GoingBackView:
    """What the Go back dialog asks."""

    heading: str
    lost: str
    confirm: str


def going_back_view(turns: Sequence[Turn], turn: Turn, *, again: bool) -> GoingBackView:
    """The dialog before going back to before ``turn``, to edit it or to try
    it again."""
    after = questions_dropped(turns, turn) - 1
    if after == 0:
        dropped = "This question and its answer"
    elif after == 1:
        dropped = "This question and the one after it, with their answers,"
    else:
        dropped = f"This question and the {after} after it, with their answers,"
    return GoingBackView(
        heading="Try this question again?" if again else "Edit this question?",
        lost=(
            f"{dropped} leave the Conversation, and the files they changed in "
            "this Project go back to how they were."
        ),
        confirm="Go back and try again" if again else "Go back and edit",
    )

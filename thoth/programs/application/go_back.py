from osiris.platform import HttpError

from thoth.programs.domain.back_outcome import BackOutcome
from thoth.programs.domain.went_back import WentBack
from thoth.programs.ports import GoesBack


class GoBack:
    """Go back to before a question: the Engine puts its files back and the
    Conversation drops it and those after it."""

    def __init__(self, harness: GoesBack) -> None:
        self._harness = harness

    def go_back(self, session: str, message: str, questions: int) -> WentBack:
        try:
            revert = self._harness.go_back(session, message, questions)
        except HttpError as error:
            return WentBack(BackOutcome.FAILED, error=str(error))
        if revert is None:
            return WentBack(BackOutcome.STILL_ANSWERING)
        if not revert.restorable:
            return WentBack(BackOutcome.NOT_RESTORABLE)
        return WentBack(BackOutcome.WENT_BACK, past=self._harness.resume(session))

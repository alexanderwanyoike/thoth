"""What a question changed, on the Canvas, and going back to before it."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from thoth.conversations import Conversation, Turn
from thoth.engine import PastTurn
from thoth.programs import ChangesRead, WentBack
from thoth.review import comment
from thoth.ui.background import Background
from thoth.ui.changes_presenter import (
    changes_note,
    going_back_view,
    questions_dropped,
    went_back_note,
)
from thoth.ui.going_back import going_back_dialog
from thoth.ui.program_work import BackWork, ChangesWork

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class QuestionChanges:
    def __init__(
        self,
        changes: ChangesWork,
        going_back: BackWork,
        *,
        conversation: Callable[[], Conversation],
        session: Callable[[], str | None],
        window: Callable[[], Drawer],
        background: Background,
        ask: Callable[[str], None],
        restore: Callable[[str, list[PastTurn]], None],
    ) -> None:
        """``restore`` puts the Conversation back as it was before a question,
        from the Engine's history of what is left."""
        self._changes = changes
        self._going_back = going_back
        self._conversation = conversation
        self._session = session
        self._window = window
        self._background = background
        self._ask = ask
        self._restore = restore

    def show_all_changes(self) -> None:
        """Every question's changes that made commits, in the order asked, read
        together so they open in that order; the newest is left on screen."""
        self._show([t for t in self._conversation().turns if t.commits])

    def show_changes(self, turn: Turn) -> None:
        """What a question changed, on the Canvas; a comment on it is asked."""
        self._show([turn])

    def _show(self, turns: list[Turn]) -> None:
        def commented(path: str, lines: tuple[int, int], text: str) -> None:
            self._ask(comment(path, lines, text))

        changes = self._changes
        # Read off the main loop: another Conversation may be on screen by then.
        session = self._session()

        def shown(reads: list[ChangesRead]) -> None:
            for turn, read in zip(turns, reads, strict=True):
                note = changes_note(read)
                if note is not None:
                    turn.note = note
                    self._window().redraw(turn)
                else:
                    self._window().show_changes(
                        turn.question, read.files, commented, session
                    )
            self._window().refresh()

        self._background(lambda: [changes.read(turn.commits) for turn in turns], shown)

    def ask_to_go_back(self, turn: Turn, again: bool = False) -> None:
        """Say what going back loses, and go back only on the person's yes."""
        dialog = going_back_dialog(
            going_back_view(self._conversation().turns, turn, again=again)
        )

        def answered(_dialog: object, response: str) -> None:
            if response == "back":
                self.go_back(turn, again)

        dialog.connect("response", answered)
        dialog.present(self._window())

    def go_back(self, turn: Turn, again: bool = False) -> None:
        """Go back to before a question: the Engine puts its files back and
        drops what came after; the question is sent ``again``, or returns to
        the composer to be changed."""
        session = self._session()
        if session is None:
            return
        going_back = self._going_back
        questions = questions_dropped(self._conversation().turns, turn)

        def went(result: WentBack) -> None:
            note = went_back_note(result)
            if note is not None:
                turn.note = note
            # Only an answer that went back has no note, and it has its past.
            elif result.past is not None:
                self._restore(session, result.past)
                if again:
                    self._ask(turn.question)
                else:
                    self._window().draft(turn.question)
            self._window().refresh()

        self._background(
            lambda: going_back.go_back(session, turn.message, questions), went
        )

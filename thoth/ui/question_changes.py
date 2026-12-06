"""What a question changed, on the Canvas, and going back to before it."""

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

from thoth.conversations import Conversation, Turn
from thoth.engine import PastTurn
from thoth.programs import ChangesRead, WentBack
from thoth.review import comment
from thoth.ui.changes_presenter import (
    changes_note,
    going_back_view,
    questions_dropped,
    went_back_note,
)
from thoth.ui.going_back import going_back_dialog
from thoth.ui.program_work import ChangesWork
from thoth.way_in import BackClient

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class ChangesHost(Protocol):
    """What a question's changes and going back read of the application,
    each time, as the Conversation on screen changes."""

    conversation: Conversation

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    @property
    def session(self) -> str | None: ...

    def window(self) -> Drawer: ...

    def ask(self, text: str) -> None: ...

    def back_to(self, session: str, past: list[PastTurn]) -> None:
        """Put the Conversation back as it was before a question, from the
        Engine's history of what is left."""


class QuestionChanges:
    def __init__(
        self, changes: ChangesWork, going_back: BackClient, host: ChangesHost
    ) -> None:
        self._changes = changes
        self._going_back = going_back
        self._host = host

    def show_all_changes(self) -> None:
        """Every question's changes that made commits, in the order asked, read
        together so they open in that order; the newest is left on screen."""
        self._show([t for t in self._host.conversation.turns if t.commits])

    def show_changes(self, turn: Turn) -> None:
        """What a question changed, on the Canvas; a comment on it is asked."""
        self._show([turn])

    def _show(self, turns: list[Turn]) -> None:
        def commented(path: str, lines: tuple[int, int], text: str) -> None:
            self._host.ask(comment(path, lines, text))

        changes = self._changes
        # Read off the main loop: another Conversation may be on screen by then.
        session = self._host.session

        def shown(reads: list[ChangesRead]) -> None:
            for turn, read in zip(turns, reads, strict=True):
                note = changes_note(read)
                if note is not None:
                    turn.note = note
                    self._host.window().redraw(turn)
                else:
                    self._host.window().show_changes(
                        turn.question, read.files, commented, session
                    )
            self._host.window().refresh()

        self._host.background(
            lambda: [changes.read(turn.commits) for turn in turns], shown
        )

    def ask_to_go_back(self, turn: Turn, again: bool = False) -> None:
        """Say what going back loses, and go back only on the person's yes."""
        dialog = going_back_dialog(
            going_back_view(self._host.conversation.turns, turn, again=again)
        )

        def answered(_dialog: object, response: str) -> None:
            if response == "back":
                self.go_back(turn, again)

        dialog.connect("response", answered)
        dialog.present(self._host.window())

    def go_back(self, turn: Turn, again: bool = False) -> None:
        """Go back to before a question: the Engine puts its files back and
        drops what came after; the question is sent ``again``, or returns to
        the composer to be changed."""
        session = self._host.session
        if session is None:
            return
        going_back = self._going_back
        questions = questions_dropped(self._host.conversation.turns, turn)

        def went(result: WentBack) -> None:
            note = went_back_note(result)
            if note is not None:
                turn.note = note
            # Only an answer that went back has no note, and it has its past.
            elif result.past is not None:
                self._host.back_to(session, result.past)
                if again:
                    self._host.ask(turn.question)
                else:
                    self._host.window().draft(turn.question)
            self._host.window().refresh()

        self._host.background(
            lambda: going_back.go_back(session, turn.message, questions), went
        )

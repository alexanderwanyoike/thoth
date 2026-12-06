"""What the window does with each change the Engine's events make: draw it,
open a web page, mark an answer unread, tell the desktop, show what ran, and
end the answer. Why the order matters is in docs/ARCHITECTURE.md, under "How
the window hears about changes"."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from gi.repository import Gio, GLib
from osiris.platform import HttpError

from thoth.changes import ProgramHistory, credit_shell_commits
from thoth.conversations import Change, Conversation, Unread, becomes_unread
from thoth.engine import (
    Action,
    Failed,
    Finished,
    FormAsked,
    Stopped,
    ToolCalled,
    ToolFinished,
)
from thoth.harness import Harness
from thoth.history import CODE_DIR, project_program
from thoth.log import HarnessLog
from thoth.notice import notice_of
from thoth.permissions import Asking
from thoth.ui.admin_cards import AdminCards
from thoth.ui.asking_presenter import AskingPresenter

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class ReactionHost(Protocol):
    """What the reactions read of the application, each time, as the
    Conversation on screen and the Engine's ports change."""

    def window(self) -> Drawer: ...

    conversation: Conversation
    backgrounded: dict[str, Conversation]
    unread: Unread
    log: HarnessLog
    harness: Harness
    home: Path
    admin_cards: AdminCards
    asking: AskingPresenter

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    @property
    def drawer_open(self) -> bool: ...

    def conversation_of(self, session: str) -> Conversation | None: ...

    def load_history(self) -> None: ...

    def update_canvas(self) -> None: ...

    def send_notification(
        self, id: str | None, notification: Gio.Notification
    ) -> None: ...


class EngineReactions:
    def __init__(
        self, host: ReactionHost, history: Callable[[], ProgramHistory]
    ) -> None:
        """``history`` is the Programs' history as it is when an answer ends."""
        self._host = host
        self._history = history

    def subscribers(self) -> tuple[Callable[[Change], None], ...]:
        """The jobs that react to a change, in the order they hear it."""
        return (
            self.draw,
            self.open_web_page,
            self.mark_unread,
            self.notify_change,
            self.log_steps,
            self.end_answer,
        )

    def _looking_at(self, conversation: Conversation) -> bool:
        return self._host.drawer_open and conversation is self._host.conversation

    def draw(self, change: Change) -> None:
        conversation = self._host.conversation_of(change.session)
        if conversation is None:
            return
        conversation.apply(change)
        self._host.window().refresh()

    def open_web_page(self, change: Change) -> None:
        conversation = self._host.conversation_of(change.session)
        if (
            isinstance(change, ToolCalled)
            and change.name == Action.FETCH
            and conversation is self._host.conversation
            and isinstance(url := change.input.get("url"), str)
        ):
            self._host.window().open_page(url)

    def mark_unread(self, change: Change) -> None:
        conversation = self._host.conversation_of(change.session)
        if conversation is not None and isinstance(change, Finished | Stopped | Failed):
            self._host.unread.ended(change, looking=self._looking_at(conversation))

    def notify_change(self, change: Change) -> None:
        """The desktop is told of a card, or of an answer that ended unread,
        when the person is not looking; the sidebar is told of a card."""
        conversation = self._host.conversation_of(change.session)
        if conversation is None:
            return
        if isinstance(change, Asking | FormAsked):
            self._waiting(change.session, conversation)
        elif becomes_unread(change, looking=self._looking_at(conversation)):
            self._notify(change.session, conversation)

    def log_steps(self, change: Change) -> None:
        """The commands each question ran, as the log has them."""
        conversation = self._host.conversation_of(change.session)
        if conversation is not None and isinstance(
            change, ToolFinished | Finished | Stopped | Failed
        ):
            ran = self._host.log.ran_by_question(change.session)
            conversation.ran(ran[-1] if ran else [])
            self._host.window().refresh()

    def end_answer(self, change: Change) -> None:
        conversation = self._host.conversation_of(change.session)
        if conversation is not None and isinstance(change, Finished | Stopped | Failed):
            self._ended(change.session, conversation)

    def _waiting(self, session: str, conversation: Conversation) -> None:
        """A card opened: the sidebar says so, and so does the desktop when
        the person is not looking at it."""
        if not self._looking_at(conversation):
            self._notify(session, conversation)
        self._host.load_history()

    def _notify(self, session: str, conversation: Conversation) -> None:
        notice = notice_of(conversation)
        notification = Gio.Notification.new(notice.title)
        notification.set_body(notice.body)
        notification.set_default_action_and_target(
            "app.open-conversation", GLib.Variant("s", session)
        )
        self._host.send_notification(session, notification)

    def _ended(self, session: str, conversation: Conversation) -> None:
        """An answer is over. One that ended off screen is let go, for the
        history to show; the changes and the Canvas are the screen's."""
        self._host.admin_cards.answer(session, None)
        if not self._host.asking.waiting(conversation):
            self._host.backgrounded.pop(session, None)
        log, harness, home = self._host.log, self._host.harness, self._host.home
        history = self._history()

        def credit() -> None:
            try:
                folder = harness.folder_of(session)
            except HttpError:
                folder = None  # Deleted meanwhile: nothing of its own to credit.
            project = project_program(folder, home) if folder is not None else None
            credit_shell_commits(log, history, session, project)

        ended = conversation.turns[-1] if conversation.turns else None

        def credited(_result: None) -> None:
            # A question asked meanwhile is the latest now; the ended one's
            # changes come back when the Conversation is opened again.
            latest = conversation.turns[-1] if conversation.turns else None
            if conversation is self._host.conversation and latest is ended:
                self._changed(session, conversation)
            self._host.load_history()

        self._host.background(credit, credited)

    def _changed(self, session: str, conversation: Conversation) -> None:
        """Put what the answer on screen changed and proposed under it."""
        asked = self._host.log.changes_by_question(session)
        changes = asked[-1] if asked else []
        conversation.changed(changes)
        proposed = self._host.log.proposals_by_question(session)
        conversation.proposed(proposed[-1] if proposed else [])
        worked_on = [c.program for c in changes if c.program]
        if worked_on:
            harness = self._host.harness
            folder = self._host.home / CODE_DIR / worked_on[0]
            self._host.background(
                lambda: harness.worked_on(session, folder),
                lambda _r: self._host.load_history(),
            )
        self._host.update_canvas()

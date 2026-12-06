"""What the window does with each change the Engine's events make: draw it,
open a web page, mark an answer unread and tell the desktop. The order is
described in docs/ARCHITECTURE.md, under "How the window hears about changes"."""

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

from gi.repository import Gio, GLib

from thoth.conversations import (
    AnswerRecorded,
    Change,
    Conversation,
    Unread,
    becomes_unread,
)
from thoth.engine import (
    Action,
    Failed,
    Finished,
    FormAsked,
    Stopped,
    ToolCalled,
)
from thoth.notice import notice_of
from thoth.permissions import Asking

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class ReactionHost(Protocol):
    """What the reactions read of the application, each time, as the
    Conversation on screen and the Engine's ports change."""

    def window(self) -> Drawer: ...

    conversation: Conversation
    unread: Unread

    @property
    def drawer_open(self) -> bool: ...

    def conversation_of(self, session: str) -> Conversation | None: ...

    def load_history(self) -> None: ...

    def update_canvas(self) -> None: ...

    def send_notification(
        self, id: str | None, notification: Gio.Notification
    ) -> None: ...


class EngineReactions:
    def __init__(self, host: ReactionHost) -> None:
        self._host = host

    def subscribers(self) -> tuple[Callable[[Change], None], ...]:
        """The jobs that react to a change, in the order they hear it."""
        return (
            self.draw,
            self.open_web_page,
            self.mark_unread,
            self.notify_change,
        )

    def _looking_at(self, conversation: Conversation) -> bool:
        return self._host.drawer_open and conversation is self._host.conversation

    def draw(self, change: Change) -> None:
        conversation = self._host.conversation_of(change.session)
        if isinstance(change, AnswerRecorded):
            if conversation is self._host.conversation:
                self._host.update_canvas()
            self._host.load_history()
        if conversation is not None:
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

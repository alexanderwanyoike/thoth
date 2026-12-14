"""What the window does with each change the Engine's events make: draw it,
open a web page. The order is
described in docs/ARCHITECTURE.md, under "How the window hears about changes"."""

import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

from gi.repository import GLib

from thoth.conversations import (
    AnswerRecorded,
    Change,
    Conversation,
    ConversationRefreshed,
)
from thoth.engine import (
    Action,
    FormAsked,
    Text,
    ToolCalled,
)
from thoth.permissions import Asking
from thoth.ui.redraw_pace import Later, RedrawPace

if TYPE_CHECKING:
    # Only for the type checker: the application imports the window.
    from thoth.ui.drawer import Drawer


class ReactionHost(Protocol):
    """What the reactions read of the application, each time, as the
    Conversation on screen and the Engine's ports change."""

    def window(self) -> Drawer: ...

    conversation: Conversation

    def conversation_of(self, session: str) -> Conversation | None: ...

    def load_history(self) -> None: ...

    def update_canvas(self) -> None: ...


class EngineReactions:
    def __init__(
        self,
        host: ReactionHost,
        later: Later = GLib.timeout_add,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._host = host
        self._words = RedrawPace(lambda: host.window().refresh(), later, clock)

    def subscribers(self) -> tuple[Callable[[Change], None], ...]:
        """The jobs that react to a change, in the order they hear it."""
        return (
            self.draw,
            self.open_web_page,
        )

    def draw(self, change: Change) -> None:
        if isinstance(change, ConversationRefreshed) and change.history:
            if change.removed and self._host.conversation.session == change.session:
                self._host.conversation = Conversation()
                self._host.window().clear()
                self._host.window().refresh()
                self._host.update_canvas()
            self._host.load_history()
            return
        conversation = self._host.conversation_of(change.session)
        if isinstance(change, Text):
            if conversation is not None:
                self._words.soon()
            return
        if isinstance(change, AnswerRecorded):
            if conversation is self._host.conversation:
                self._host.update_canvas()
            self._host.load_history()
        if conversation is not None:
            if isinstance(change, Asking | FormAsked):
                self._host.load_history()
            self._host.window().refresh()

    def open_web_page(self, change: Change) -> None:
        if (
            isinstance(change, ToolCalled)
            and change.name == Action.FETCH
            and self._host.conversation_of(change.session) is self._host.conversation
            and change.fields.url
        ):
            self._host.window().open_page(change.fields.url)

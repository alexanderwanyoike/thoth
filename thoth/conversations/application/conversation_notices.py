from collections.abc import Callable

from thoth.conversations.application.live_conversations import LiveConversations
from thoth.conversations.application.screen_presence import ScreenPresence
from thoth.conversations.application.unread import Unread
from thoth.conversations.domain import Change, Notice, notice_of
from thoth.conversations.ports import Notices
from thoth.engine import Failed, Finished, FormAsked, Stopped
from thoth.permissions import Asking


class ConversationNotices:
    def __init__(
        self,
        live: LiveConversations,
        screens: ScreenPresence,
        unread: Unread,
        notices: Notices,
        dispatch: Callable[[Callable[[], None]], None] = lambda work: work(),
    ) -> None:
        self._live = live
        self._screens = screens
        self._unread = unread
        self._notices = notices
        self._announced: dict[str, bool] = {}
        self._dispatch = dispatch

    def show(self, screen: str, session: str | None, *, visible: bool) -> bool:
        self._screens.show(screen, session, visible=visible)
        if not visible or session is None:
            return False
        unread = self.read_if_unread(session)
        if self._announced.get(session, False):
            self._read(session)
        return unread

    def changed(self, change: Change) -> None:
        conversation = self._live.get(change.session)
        if conversation is None:
            return
        looking = self._screens.looking(change.session)
        if isinstance(change, Asking | FormAsked):
            if not looking:
                self._send(change.session, notice_of(conversation))
        elif isinstance(change, Finished | Stopped | Failed) and self._unread.ended(
            change, looking=looking
        ):
            self._send(change.session, notice_of(conversation))

    def read_if_unread(self, session: str | None) -> bool:
        if session is None or session not in self._unread.sessions():
            return False
        self._read(session)
        return True

    def read(self, session: str) -> None:
        self._dispatch(lambda: self._read(session))

    def _read(self, session: str) -> None:
        announced = self._announced.get(session, True)
        self._unread.read(session)
        if announced:
            self._announced[session] = False
            self._notices.withdraw(session)

    def _send(self, session: str, notice: Notice) -> None:
        self._announced[session] = True
        self._notices.send(session, notice)

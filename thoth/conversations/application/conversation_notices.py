from thoth.conversations.application.live_conversations import LiveConversations
from thoth.conversations.application.screen_presence import ScreenPresence
from thoth.conversations.application.unread import Unread
from thoth.conversations.domain import Change, notice_of
from thoth.conversations.ports import Notices
from thoth.engine import Failed, Finished, Stopped


class ConversationNotices:
    def __init__(
        self,
        live: LiveConversations,
        screens: ScreenPresence,
        unread: Unread,
        notices: Notices,
    ) -> None:
        self._live = live
        self._screens = screens
        self._unread = unread
        self._notices = notices

    def changed(self, change: Change) -> None:
        conversation = self._live.get(change.session)
        if conversation is None:
            return
        if isinstance(change, Finished | Stopped | Failed) and self._unread.ended(
            change, looking=self._screens.looking(change.session)
        ):
            self._notices.send(change.session, notice_of(conversation))

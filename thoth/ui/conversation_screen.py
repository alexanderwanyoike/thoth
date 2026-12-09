from collections.abc import Callable

from thoth.conversations import Conversation, Opened
from thoth.way_in import ScreenClient


class ConversationScreen:
    """The Screen's selection and its draft before the first question opens."""

    def __init__(
        self,
        screens: ScreenClient,
        presence: Callable[[str | None, bool], None],
        lookup: Callable[[str], Conversation | None],
    ) -> None:
        self._screens = screens
        self._presence = presence
        self._lookup = lookup
        self._visible = False
        self._draft = Conversation()
        self._session: str | None = None
        self._selected: Conversation | None = None

    @property
    def current(self) -> Conversation:
        if self._session is not None:
            found = self._lookup(self._session) or self._selected
            if found is not None:
                return found
        return self._draft

    def show(self, conversation: Conversation) -> None:
        self._session = conversation.session
        if self._session is None:
            self._draft = conversation
            self._selected = None
        else:
            self._selected = conversation
            self._draft = Conversation()
        self._presence(self._session, self._visible)

    def opened(self, change: Opened) -> None:
        if change.conversation is self._draft:
            self._draft.session = change.session
            self._session = change.session
            self._selected = change.conversation
            self._draft = Conversation()
            self._presence(self._session, self._visible)

    def visible(self, visible: bool) -> None:
        self._visible = visible
        self._presence(self._session, visible)

    def off_screen(
        self, working: Callable[[Conversation], bool]
    ) -> dict[str, Conversation]:
        return {
            session: talk
            for session, talk in self._screens.live().items()
            if session != self._session and (talk.busy or working(talk))
        }

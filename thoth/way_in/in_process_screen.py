from collections.abc import Callable

from thoth.conversations import Conversation


class InProcessScreen:
    def __init__(
        self,
        show: Callable[[str | None, bool], bool],
        live: Callable[[], dict[str, Conversation]],
        unread: Callable[[], frozenset[str]],
    ) -> None:
        self._show = show
        self._live = live
        self._unread = unread

    def show(self, session: str | None, *, visible: bool) -> bool:
        return self._show(session, visible)

    def live(self) -> dict[str, Conversation]:
        return self._live()

    def unread(self) -> frozenset[str]:
        return self._unread()

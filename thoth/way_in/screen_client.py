from typing import Protocol

from thoth.conversations import Conversation


class ScreenClient(Protocol):
    def show(self, session: str | None, *, visible: bool) -> bool: ...

    def live(self) -> dict[str, Conversation]: ...

    def unread(self) -> frozenset[str]: ...

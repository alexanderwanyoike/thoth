from typing import Protocol

from thoth.conversations import Conversation, Turn
from thoth.picker import Reference


class AskingClient(Protocol):
    """The asking reports refer to the Screen's local pending question. A
    transport correlates that question using a request ID, not wire object
    identity. The in-process client can use the same local objects.
    """

    def ask(
        self, conversation: Conversation, turn: Turn, references: tuple[Reference, ...]
    ) -> None: ...

    def queue(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None: ...

    def send_now(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None: ...

    def take_back(self, session: str, message: str) -> None: ...

    def stop(self, session: str | None) -> None: ...

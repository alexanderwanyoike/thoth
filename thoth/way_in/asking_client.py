from typing import Protocol

from thoth.conversations import Conversation, Turn
from thoth.picker import Reference


class AskingClient(Protocol):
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

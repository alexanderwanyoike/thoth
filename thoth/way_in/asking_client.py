from typing import Protocol

from thoth.conversations import Conversation, Turn
from thoth.engine import Question


class AskingClient(Protocol):
    """The asking reports refer to the Screen's local pending question. A
    transport correlates that question using a request ID, not wire object
    identity. The in-process client can use the same local objects.
    """

    def ask(
        self, conversation: Conversation, turn: Turn, question: Question
    ) -> None: ...

    def queue(self, conversation: Conversation, question: Question) -> None: ...

    def send_now(self, conversation: Conversation, question: Question) -> None: ...

    def take_back(self, session: str, message: str) -> None: ...

    def stop(self, session: str | None) -> None: ...

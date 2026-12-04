from dataclasses import dataclass

from thoth.conversations.domain import Conversation, Queued
from thoth.conversations.ports import AskingReports, Asks
from thoth.picker import Reference


@dataclass(frozen=True)
class Queue:
    """Send a question while an answer runs. Queued, it waits in the Engine's
    inbox and steers the answer at its next step; sent now, it cuts in and
    waits shown until the Engine, having stopped the step under way, takes
    it next."""

    _harness: Asks
    _reports: AskingReports

    def queue(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None:
        self._waiting(conversation, text, self._harness.ask(text, references))

    def send_now(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None:
        self._waiting(conversation, text, self._harness.send_now(text, references))

    def _waiting(self, conversation: Conversation, text: str, message: str) -> None:
        self._reports.report(Queued(conversation, message, text))

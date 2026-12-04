from dataclasses import dataclass

from thoth.conversations.domain import Conversation, Queued
from thoth.conversations.ports import AskingReports, Asks
from thoth.picker import Reference


@dataclass(frozen=True)
class Queue:
    """Send a question while an answer runs. It waits in the Engine's inbox
    and steers the answer at its next step."""

    _harness: Asks
    _reports: AskingReports

    def queue(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None:
        message = self._harness.ask(text, references)
        self._reports.report(Queued(conversation, message, text))

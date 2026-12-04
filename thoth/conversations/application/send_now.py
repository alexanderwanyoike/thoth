from dataclasses import dataclass

from thoth.conversations.domain import Conversation, Queued
from thoth.conversations.ports import AskingReports, Asks
from thoth.picker import Reference


@dataclass(frozen=True)
class SendNow:
    """Send a question while an answer runs, cutting in. It waits shown until
    the Engine, having stopped the step under way, takes it next."""

    _harness: Asks
    _reports: AskingReports

    def send_now(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None:
        message = self._harness.send_now(text, references)
        self._reports.report(Queued(conversation, message, text))

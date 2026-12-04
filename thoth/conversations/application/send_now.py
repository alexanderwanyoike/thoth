from thoth.conversations.domain import Queued
from thoth.conversations.domain.conversation import Conversation
from thoth.conversations.ports import AskingReports, Asks
from thoth.picker import Reference


class SendNow:
    """Send a question while an answer runs, cutting in. It waits shown until
    the Engine, having stopped the step under way, takes it next."""

    def __init__(self, harness: Asks, reports: AskingReports) -> None:
        self._harness = harness
        self._reports = reports

    def send_now(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None:
        message = self._harness.send_now(text, references)
        self._reports.report(Queued(conversation, message, text))

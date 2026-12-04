from thoth.conversations.domain import Queued
from thoth.conversations.domain.conversation import Conversation
from thoth.conversations.ports import AskingReports, Asks
from thoth.picker import Reference


class Queue:
    """Send a question while an answer runs. It waits in the Engine's inbox
    and steers the answer at its next step."""

    def __init__(self, harness: Asks, reports: AskingReports) -> None:
        self._harness = harness
        self._reports = reports

    def queue(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None:
        message = self._harness.ask(text, references)
        self._reports.report(Queued(conversation, message, text))

from dataclasses import dataclass

from thoth.conversations.application.kept_question import keep_sent, kept_question
from thoth.conversations.application.offered_only import offered_only
from thoth.conversations.domain import Conversation, Queued
from thoth.conversations.ports import AskingReports, Asks, KeptCopies, Picks
from thoth.engine import Question


@dataclass(frozen=True)
class Queue:
    """Send a question while an answer runs. Queued, it waits in the Engine's
    inbox and steers the answer at its next step. Sent now, it cuts in. It
    shows as waiting until the Engine stops the step under way and takes it
    next."""

    _harness: Asks
    _reports: AskingReports
    _copies: KeptCopies
    _picks: Picks

    def queue(self, conversation: Conversation, question: Question) -> None:
        if conversation.session is not None:
            offered_only(self._picks, self._harness, conversation, question.references)
            kept = kept_question(question, self._copies, conversation.session)
            _, message = self._harness.ask(conversation.session, kept)
            keep_sent(self._copies, conversation.session, message, kept)
            self._waiting(conversation, question.text, message)

    def send_now(self, conversation: Conversation, question: Question) -> None:
        if conversation.session is not None:
            offered_only(self._picks, self._harness, conversation, question.references)
            kept = kept_question(question, self._copies, conversation.session)
            message = self._harness.send_now(conversation.session, kept)
            keep_sent(self._copies, conversation.session, message, kept)
            self._waiting(conversation, question.text, message)

    def _waiting(self, conversation: Conversation, text: str, message: str) -> None:
        self._reports.report(Queued(conversation, message, text))

from dataclasses import dataclass

from osiris.platform import HttpError

from thoth.conversations.application.kept_question import keep_sent, kept_question
from thoth.conversations.domain import (
    Conversation,
    NoKeptCopy,
    NotSent,
    Opened,
    Sent,
    Turn,
)
from thoth.conversations.ports import AskingReports, Asks, KeptCopies
from thoth.engine import AttachmentRefused, Question


@dataclass(frozen=True)
class Ask:
    """Send a question shown as ``turn``, and report whether it went."""

    _harness: Asks
    _reports: AskingReports
    _copies: KeptCopies

    def ask(self, conversation: Conversation, turn: Turn, question: Question) -> None:
        try:
            kept = kept_question(question, self._copies, conversation.session)
            session, message = self._harness.ask(
                conversation.session,
                kept,
                directory=conversation.folder,
                opened=lambda session: self._reports.report(
                    Opened(conversation, session)
                ),
            )
        except (HttpError, AttachmentRefused, NoKeptCopy) as error:
            self._reports.report(NotSent(turn, str(error)))
            return
        kept_now = keep_sent(self._copies, session, message, kept)
        self._reports.report(Sent(turn, message, kept_now))

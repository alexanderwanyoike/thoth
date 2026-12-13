from dataclasses import dataclass

from osiris.platform import HttpError

from thoth.conversations.application.kept_question import kept_question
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
            kept = kept_question(question, self._copies)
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
        if kept.attachments:
            self._copies.sent(session, message, kept.attachments)
        self._reports.report(Sent(turn, message))

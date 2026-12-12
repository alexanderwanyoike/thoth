from dataclasses import dataclass

from osiris.platform import HttpError

from thoth.conversations.domain import Conversation, NotSent, Opened, Sent, Turn
from thoth.conversations.ports import AskingReports, Asks
from thoth.engine import AttachmentRefused, Question


@dataclass(frozen=True)
class Ask:
    """Send a question shown as ``turn``, and report whether it went."""

    _harness: Asks
    _reports: AskingReports

    def ask(self, conversation: Conversation, turn: Turn, question: Question) -> None:
        try:
            _, message = self._harness.ask(
                conversation.session,
                question,
                directory=conversation.folder,
                opened=lambda session: self._reports.report(
                    Opened(conversation, session)
                ),
            )
        except (HttpError, AttachmentRefused) as error:
            self._reports.report(NotSent(turn, str(error)))
            return
        self._reports.report(Sent(turn, message))

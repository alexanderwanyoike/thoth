from dataclasses import dataclass

from osiris.platform import HttpError

from thoth.conversations.domain import Conversation, NotSent, Opened, Sent, Turn
from thoth.conversations.ports import AskingReports, Asks
from thoth.picker import Reference


@dataclass(frozen=True)
class Ask:
    """Send a question shown as ``turn``, and report whether it went."""

    _harness: Asks
    _reports: AskingReports

    def ask(
        self, conversation: Conversation, turn: Turn, references: tuple[Reference, ...]
    ) -> None:
        try:
            _, message = self._harness.ask(
                conversation.session,
                turn.question,
                references,
                directory=conversation.folder,
                opened=lambda session: self._reports.report(
                    Opened(conversation, session)
                ),
            )
        except HttpError as error:
            self._reports.report(NotSent(turn, str(error)))
            return
        self._reports.report(Sent(turn, message))

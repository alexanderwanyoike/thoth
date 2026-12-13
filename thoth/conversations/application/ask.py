from dataclasses import dataclass

from osiris.platform import HttpError

from thoth.conversations.application.offered_only import offered_only
from thoth.conversations.domain import (
    Conversation,
    NotSent,
    Opened,
    ReferenceRefused,
    Sent,
    Turn,
)
from thoth.conversations.ports import AskingReports, Asks, Picks
from thoth.picker import Reference


@dataclass(frozen=True)
class Ask:
    """Send a question shown as ``turn``, and report whether it went."""

    _harness: Asks
    _reports: AskingReports
    _picks: Picks

    def ask(
        self, conversation: Conversation, turn: Turn, references: tuple[Reference, ...]
    ) -> None:
        try:
            offered_only(self._picks, self._harness, conversation, references)
            _, message = self._harness.ask(
                conversation.session,
                turn.question,
                references,
                directory=conversation.folder,
                opened=lambda session: self._reports.report(
                    Opened(conversation, session)
                ),
            )
        except (HttpError, ReferenceRefused) as error:
            self._reports.report(NotSent(turn, str(error)))
            return
        self._reports.report(Sent(turn, message))

from collections.abc import Callable
from dataclasses import dataclass

from thoth.conversations.domain import Conversation, NotSent, Opened, Sent, Turn
from thoth.conversations.ports import AskingReports, Asks
from thoth.engine import EngineError, ModelRef, Opening, a_person_asks
from thoth.picker import Reference


@dataclass(frozen=True)
class Ask:
    """Send a question shown as ``turn``, and report whether it went."""

    _harness: Asks
    _reports: AskingReports
    #: The Default model, read at each question, as the person may change it.
    _default_model: Callable[[], ModelRef | None]

    def ask(
        self, conversation: Conversation, turn: Turn, references: tuple[Reference, ...]
    ) -> None:
        try:
            with a_person_asks():
                _, message = self._harness.ask(
                    conversation.session,
                    turn.question,
                    references,
                    opening=Opening(
                        conversation.folder, conversation.model or self._default_model()
                    ),
                    opened=lambda session: self._reports.report(
                        Opened(conversation, session)
                    ),
                )
        except EngineError as error:
            self._reports.report(NotSent(turn, str(error)))
            return
        self._reports.report(Sent(turn, message))

from dataclasses import dataclass

from osiris.platform import HttpError

from thoth.conversations.domain import NotSent, Sent, Turn
from thoth.conversations.ports import AskingReports, Asks
from thoth.picker import Reference


@dataclass(frozen=True)
class Ask:
    """Send a question shown as ``turn``, and report whether it went."""

    _harness: Asks
    _reports: AskingReports

    def ask(self, turn: Turn, text: str, references: tuple[Reference, ...]) -> None:
        try:
            message = self._harness.ask(text, references)
        except HttpError as error:
            self._reports.report(NotSent(turn, str(error)))
            return
        self._reports.report(Sent(turn, message))

from osiris.platform import HttpError

from thoth.conversations.domain import NotSent, Sent
from thoth.conversations.domain.conversation import Turn
from thoth.conversations.ports import AskingReports, Asks
from thoth.picker import Reference


class Ask:
    """Send a question shown as ``turn``, and report whether it went."""

    def __init__(self, harness: Asks, reports: AskingReports) -> None:
        self._harness = harness
        self._reports = reports

    def ask(self, turn: Turn, text: str, references: tuple[Reference, ...]) -> None:
        try:
            message = self._harness.ask(text, references)
        except HttpError as error:
            self._reports.report(NotSent(turn, str(error)))
            return
        self._reports.report(Sent(turn, message))

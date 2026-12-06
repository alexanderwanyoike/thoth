from collections.abc import Callable

from thoth.conversations import (
    AskingChange,
    AskingJobs,
    Change,
    Conversation,
    HistoryJobs,
    HistoryRead,
    Turn,
)
from thoth.engine import PastTurn
from thoth.picker import Reference
from thoth.programs import GoBack, WentBack
from thoth.status import Status
from thoth.way_in.report_source import ReportSource


class InProcessClient:
    def __init__(
        self,
        asking: AskingJobs,
        history: HistoryJobs,
        back: GoBack,
        changes: ReportSource[Change],
        asking_reports: ReportSource[AskingChange],
    ) -> None:
        self._asking = asking
        self._history = history
        self._back = back
        self._changes = changes
        self._asking_reports = asking_reports

    def ask(
        self, conversation: Conversation, turn: Turn, references: tuple[Reference, ...]
    ) -> None:
        self._asking.ask.ask(conversation, turn, references)

    def queue(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None:
        self._asking.queue.queue(conversation, text, references)

    def send_now(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> None:
        self._asking.queue.send_now(conversation, text, references)

    def take_back(self, session: str, message: str) -> None:
        self._asking.take_back.take_back(session, message)

    def stop(self, session: str | None) -> None:
        self._asking.stop.stop(session)

    def load_history(self) -> HistoryRead:
        return self._history.load.load()

    def history_statuses(self) -> dict[str, Status]:
        return self._history.details.statuses()

    def conversation(self, session: str) -> Conversation | None:
        return self._history.details.conversation(session)

    def open_past(self, session: str) -> Conversation:
        return self.restore_past(session, self._history.open.open(session))

    def restore_past(self, session: str, past: list[PastTurn]) -> Conversation:
        return self._history.details.restored(session, past)

    def refresh_records(self, session: str) -> None:
        self._history.details.refresh_records(session)

    def forget(self, session: str) -> None:
        self._history.details.forget(session)

    def archive(self, session: str) -> None:
        self._history.archive.archive(session)

    def delete(self, session: str) -> None:
        self._history.delete.delete(session)

    def go_back(self, session: str, message: str, questions: int) -> WentBack:
        return self._back.go_back(session, message, questions)

    def subscribe_changes(self, *subscribers: Callable[[Change], None]) -> None:
        self._changes.subscribe(*subscribers)

    def subscribe_asking(self, *subscribers: Callable[[AskingChange], None]) -> None:
        self._asking_reports.subscribe(*subscribers)

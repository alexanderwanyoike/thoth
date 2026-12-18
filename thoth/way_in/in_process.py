from collections.abc import Callable
from pathlib import Path

from thoth.conversations import (
    AskingChange,
    Change,
    Conversation,
    HistoryRead,
    Turn,
)
from thoth.engine import Question
from thoth.programs import WentBack
from thoth.status import Status
from thoth.way_in.in_process_parts import InProcessParts


class InProcessClient:
    def __init__(self, parts: InProcessParts) -> None:
        self._asking = parts.asking
        self._history = parts.history
        self._back = parts.back
        self._changes = parts.changes
        self._asking_reports = parts.asking_reports
        self.cards = parts.cards
        self.programs = parts.programs
        self.accounts = parts.accounts
        self.workspace = parts.workspace
        self.engine = parts.engine
        self.screen = parts.screen
        self.skills = parts.skills
        self.connectors = parts.connectors
        self.rules = parts.rules
        self.auto_mode = parts.auto_mode
        self.attachments = parts.attachments
        self.embeds = parts.embeds

    def ask(self, conversation: Conversation, turn: Turn, question: Question) -> None:
        self._asking.ask.ask(conversation, turn, question)

    def queue(self, conversation: Conversation, question: Question) -> None:
        self._asking.queue.queue(conversation, question)

    def send_now(self, conversation: Conversation, question: Question) -> None:
        self._asking.queue.send_now(conversation, question)

    def take_back(self, session: str, message: str) -> None:
        self._asking.take_back.take_back(session, message)
        self._history.on_main(lambda: self._history.details.unqueued(session, message))

    def stop(self, session: str | None) -> None:
        self._asking.stop.stop(session)

    def load_history(self) -> HistoryRead:
        return self._history.load.load()

    def history_statuses(self) -> dict[str, Status]:
        return self._history.details.statuses()

    def conversation(self, session: str) -> Conversation | None:
        return self._history.details.conversation(session)

    def open_past(self, session: str) -> Conversation:
        live = self._history.on_main(
            lambda: self._history.details.conversation(session)
        )
        if live is not None:
            self._history.open.mark_read(session)
            changes, proposals = self._history.details.read_records(session)
            refreshed = self._history.on_main(
                lambda: self._history.details.apply_records(session, changes, proposals)
            )
            if refreshed is not None:
                return refreshed
        past = self._history.open.open(session)
        built = self._history.details.restored(session, past)
        return self._history.on_main(
            lambda: self._history.details.opened_built(session, built)
        )

    def archive(self, session: str) -> None:
        self._history.archive.archive(session)

    def delete(self, session: str) -> None:
        self._history.delete.delete(session)
        self._history.on_main(lambda: self._history.details.forget(session))

    def create_project(self, name: str, folder: str) -> None:
        self._history.projects.create(name, Path(folder))

    def remove_project(self, folder: str) -> None:
        self._history.projects.remove(Path(folder))

    def go_back(self, session: str, message: str, questions: int) -> WentBack:
        result = self._back.go_back(session, message, questions)
        past = result.past
        if past is not None:
            self._history.on_main(lambda: self._history.details.replaced(session, past))
        return result

    def subscribe_changes(self, *subscribers: Callable[[Change], None]) -> None:
        self._changes.subscribe(*subscribers)

    def subscribe_asking(self, *subscribers: Callable[[AskingChange], None]) -> None:
        self._asking_reports.subscribe(*subscribers)

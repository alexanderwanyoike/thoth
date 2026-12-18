from collections.abc import Callable, Collection
from pathlib import Path

from thoth.conversations.application.live_conversations import LiveConversations
from thoth.conversations.application.past_records import PastRecords
from thoth.conversations.application.unread import Unread
from thoth.conversations.domain import Conversation, State
from thoth.engine import PastTurn
from thoth.log import Change as ProgramChange
from thoth.proposals import Proposal
from thoth.status import Status, status_of


class HistoryDetails:
    def __init__(
        self,
        live: LiveConversations,
        unread: Unread,
        records: PastRecords,
        running: Callable[[], Collection[str]],
        folder: Callable[[str], Path | None],
    ) -> None:
        self._live = live
        self._unread = unread
        self._log = records.log
        self._attachments = records.attachments
        self._running = running
        self._folder = folder

    def statuses(self) -> dict[str, Status]:
        running, unread = set(self._running()), self._unread.sessions()
        waiting = {s for s, c in self._live.all().items() if c.waits_for_person}
        found = {
            session: status_of(session, running=running, waiting=waiting, unread=unread)
            for session in running | unread | waiting
        }
        return {session: status for session, status in found.items() if status}

    def conversation(self, session: str) -> Conversation | None:
        return self._live.get(session)

    def restored(self, session: str, past: list[PastTurn]) -> Conversation:
        conversation = Conversation.restored(
            past,
            tokens_spent=self._log.tokens_spent(session),
            changes=self._log.changes_by_question(session),
            proposals=self._log.proposals_by_question(session),
            attachments=self._attachments.sent_in(session),
        )
        conversation.session = session
        conversation.folder = self._folder(session)
        return conversation

    def opened(self, session: str, past: list[PastTurn]) -> Conversation:
        live = self._live.get(session)
        if live is None:
            return self.replaced(session, past)
        self.refresh_records(session)
        return live

    def opened_built(self, session: str, built: Conversation) -> Conversation:
        live = self._live.get(session)
        if live is None:
            self._live.keep(session, built)
            return built
        return live

    def read_records(
        self, session: str
    ) -> tuple[list[list[ProgramChange]], list[list[Proposal]]]:
        return (
            self._log.changes_by_question(session),
            self._log.proposals_by_question(session),
        )

    def apply_records(
        self,
        session: str,
        changes: list[list[ProgramChange]],
        proposals: list[list[Proposal]],
    ) -> Conversation | None:
        live = self._live.get(session)
        if live is not None and not live.busy and not live.waiting:
            live.restore_records(changes, proposals)
        return live

    def replaced(self, session: str, past: list[PastTurn]) -> Conversation:
        conversation = self.restored(session, past)
        self._live.keep(session, conversation)
        return conversation

    def restore_running(
        self, active: frozenset[str], *, restarted: bool = False
    ) -> tuple[str, ...]:
        for session in active:
            talk = self._live.get(session)
            if talk is not None and talk.turns and not talk.busy:
                turn = talk.turns[-1]
                turn.move(State.ANSWERING)
                turn.finished = None
        if not restarted:
            return ()
        return tuple(
            session
            for session, talk in self._live.all().items()
            if session not in active and talk.busy and talk.turns[-1].message
        )

    def refresh_records(self, session: str) -> None:
        live = self._live.get(session)
        if live is not None and not live.busy and not live.waiting:
            live.restore_records(
                self._log.changes_by_question(session),
                self._log.proposals_by_question(session),
            )

    def unqueued(self, session: str, message: str) -> None:
        if (talk := self._live.get(session)) is not None:
            talk.unqueued(message)

    def forget(self, session: str) -> None:
        self._live.forget(session)

from collections.abc import Callable
from pathlib import Path
from threading import Lock

from thoth.conversations import (
    AskingChange,
    Conversation,
    NotSent,
    Opened,
    Queued,
    Sent,
    Turn,
)
from thoth.engine import ModelRef, Opening
from thoth.glib_loop import call_on_main_loop
from thoth.picker import Reference
from thoth.way_in.client import Client
from thoth.way_in.pending_question import PendingQuestion
from thoth.way_in.rpc_message import Message
from thoth.way_in.service_reports import ScopedEmit

type Origin = tuple[str, str]


class ServiceQuestions:
    def __init__(
        self, client: Client, emit: ScopedEmit, refresh: Callable[[str], None]
    ) -> None:
        self._client = client
        self._emit = emit
        self._refresh = refresh
        self._pending: dict[Origin, PendingQuestion] = {}
        self._queue_locks: dict[str, Lock] = {}

    def ask(
        self,
        session: str | None,
        opening: Opening,
        text: str,
        references: tuple[Reference, ...],
        token: Origin,
    ) -> None:
        """With no ``session``, a new Conversation opens where and on the
        model its draft on the screen named."""
        talk = self._conversation(session, opening.directory, opening.model)
        turn = call_on_main_loop(lambda: self._prepare(talk, text, token))
        try:
            self._client.ask(talk, turn, references)
        except Exception:
            call_on_main_loop(lambda: self._pending.pop(token, None))
            raise

    def queue(
        self,
        session: str,
        text: str,
        references: tuple[Reference, ...],
        token: Origin,
    ) -> None:
        self._send(self._client.queue, session, text, references, token)

    def send_now(
        self,
        session: str,
        text: str,
        references: tuple[Reference, ...],
        token: Origin,
    ) -> None:
        self._send(self._client.send_now, session, text, references, token)

    def _conversation(
        self, session: str | None, folder: Path | None, model: ModelRef | None
    ) -> Conversation:
        if session is None:
            draft = Conversation(folder=folder)
            draft.model = model
            return draft
        talk = call_on_main_loop(lambda: self._client.conversation(session))
        if talk is None:
            talk = self._client.open_past(session)
        return talk

    def _prepare(self, talk: Conversation, text: str, token: Origin) -> Turn:
        if token in self._pending:
            raise ValueError("Duplicate request token")
        if talk.busy:
            raise ValueError("Conversation is already working")
        turn = talk.asked(text)
        self._remember(token, PendingQuestion(talk, turn))
        if talk.session is not None:
            self._refresh(talk.session)
        return turn

    def _remember(self, token: Origin, pending: PendingQuestion) -> None:
        if token in self._pending:
            raise ValueError("Duplicate request token")
        self._pending[token] = pending

    def _send(
        self,
        send: Callable[[Conversation, str, tuple[Reference, ...]], None],
        session: str,
        text: str,
        references: tuple[Reference, ...],
        token: Origin,
    ) -> None:
        lock = call_on_main_loop(lambda: self._queue_locks.setdefault(session, Lock()))
        with lock:
            talk = self._conversation(session, None, None)
            call_on_main_loop(
                lambda: self._remember(token, PendingQuestion(talk, None))
            )
            try:
                send(talk, text, references)
                # Wait for the report before another queue uses this Conversation.
                call_on_main_loop(lambda: None)
            except Exception:
                call_on_main_loop(lambda: self._pending.pop(token, None))
                raise

    def changed(self, change: AskingChange) -> None:
        for token, pending in tuple(self._pending.items()):
            if self._matches(change, pending):
                self._report(token, change)
                if pending.conversation.session is not None:
                    self._refresh(pending.conversation.session)
                return

    @staticmethod
    def _matches(change: AskingChange, pending: PendingQuestion) -> bool:
        if isinstance(change, Opened):
            return (
                change.conversation is pending.conversation and pending.turn is not None
            )
        if isinstance(change, Queued):
            return change.conversation is pending.conversation and pending.turn is None
        return change.turn is pending.turn

    def _report(self, token: Origin, change: AskingChange) -> None:
        report: Message = {"type": "asking_report", "token": token[1]}
        match change:
            case Opened(_, session):
                report |= {"event": "opened", "session": session}
            case Sent(_, message):
                report |= {"event": "sent", "message": message}
            case NotSent(_, error):
                report |= {"event": "not_sent", "error": error}
            case Queued(_, message, text):
                report |= {"event": "queued", "message": message, "text": text}
        if not isinstance(change, Opened):
            self._pending.pop(token)
        self._emit("Asking", report, frozenset({token[0]}))

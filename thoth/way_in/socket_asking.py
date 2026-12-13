from collections.abc import Callable
from threading import Lock
from typing import cast
from uuid import uuid4

from thoth.conversations import (
    AskingChange,
    Conversation,
    NotSent,
    Opened,
    Queued,
    Sent,
    Turn,
)
from thoth.engine import Attachment, Question
from thoth.way_in.attachment import AttachmentForm, decode_attachment
from thoth.way_in.conversations_view import ConversationsView
from thoth.way_in.pending_question import PendingQuestion
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.rpc_message import Message
from thoth.way_in.socket_area import SocketArea


class SocketAsking(SocketArea):
    def __init__(self, rpc: RpcClient, view: ConversationsView) -> None:
        super().__init__(rpc)
        self._view = view
        self._pending: dict[str, PendingQuestion] = {}
        self._lock = Lock()
        self._subscribers: list[Callable[[AskingChange], None]] = []

    def subscribe(self, *subscribers: Callable[[AskingChange], None]) -> None:
        self._subscribers.extend(subscribers)

    def ask(self, conversation: Conversation, turn: Turn, question: Question) -> None:
        position = next(
            (at for at, each in enumerate(conversation.turns) if each is turn), None
        )
        self._send(
            "conversation.ask",
            PendingQuestion(conversation, turn, position),
            conversation.session,
            conversation.folder,
            question.text,
            question.references,
            question.attachments,
        )

    def queue(self, conversation: Conversation, question: Question) -> None:
        self._send(
            "conversation.queue",
            PendingQuestion(conversation, None),
            conversation.session,
            question.text,
            question.references,
            question.attachments,
        )

    def send_now(self, conversation: Conversation, question: Question) -> None:
        self._send(
            "conversation.send_now",
            PendingQuestion(conversation, None),
            conversation.session,
            question.text,
            question.references,
            question.attachments,
        )

    def _send(self, method: str, pending: PendingQuestion, *args: object) -> None:
        token = str(uuid4())
        with self._lock:
            self._pending[token] = pending
        try:
            self._call(method, *args, token)
        except Exception:
            self._view.on_owner(lambda: self._unconfirmed(token))
            raise

    def _unconfirmed(self, token: str) -> None:
        with self._lock:
            pending = self._pending.pop(token, None)
        if pending is None or pending.turn is None:
            return
        problem = "Delivery was not confirmed. Check history before trying again."
        turns = pending.turns()
        if any(turn.message for turn in turns):
            return
        for turn in turns:
            turn.not_sent(problem)
        for subscriber in self._subscribers:
            subscriber(NotSent(pending.turn, problem))

    def changed(self, report: Message) -> None:
        token = report.get("token")
        if not isinstance(token, str):
            return
        with self._lock:
            pending = self._pending.get(token)
            if report.get("event") != "opened":
                self._pending.pop(token, None)
        if pending is not None and (change := self._apply(pending, report)) is not None:
            for subscriber in self._subscribers:
                subscriber(change)

    def _apply(self, pending: PendingQuestion, report: Message) -> AskingChange | None:
        talk, turn = pending.conversation, pending.turn
        match report.get("event"):
            case "opened" if isinstance(session := report.get("session"), str):
                talk.session = session
                self._view.keep(talk)
                return Opened(talk, session)
            case "sent" if turn is not None and isinstance(
                message := report.get("message"), str
            ):
                kept = _kept(report.get("attachments"))
                for each in pending.turns():
                    each.message = message
                    each.attachments = kept or each.attachments
                return Sent(turn, message, kept)
            case "not_sent" if turn is not None and isinstance(
                error := report.get("error"), str
            ):
                for each in pending.turns():
                    each.not_sent(error)
                return NotSent(turn, error)
            case "queued" if isinstance(
                message := report.get("message"), str
            ) and isinstance(text := report.get("text"), str):
                talk.queued(message, text)
                return Queued(talk, message, text)
        return None


def _kept(forms: object) -> tuple[Attachment, ...]:
    """The pictures a sent report names; one it cannot read is left out, as
    the question went either way."""
    if not isinstance(forms, list):
        return ()
    kept = []
    for form in forms:
        try:
            kept.append(decode_attachment(cast(AttachmentForm, form)))
        except KeyError, TypeError:
            continue
    return tuple(kept)

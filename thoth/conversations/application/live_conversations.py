from typing import Protocol

from thoth.conversations.domain import (
    AdminClosed,
    AdminOpened,
    AnswerRecorded,
    AskingChange,
    Change,
    Conversation,
    ConversationRefreshed,
    FormResolved,
    FormSubmitting,
    NotSent,
    Opened,
    Queued,
    Sent,
)
from thoth.engine import OPENCODE, Abilities


class SessionEngines(Protocol):
    """Which Engine holds a Conversation, and what it can do there."""

    def engine_of(self, session: str) -> str: ...

    def abilities_of(self, session: str) -> Abilities: ...


class OneEngine:
    """Every Conversation on opencode, as before there was a choice."""

    def engine_of(self, _session: str) -> str:
        return OPENCODE

    def abilities_of(self, _session: str) -> Abilities:
        return Abilities()


class LiveConversations:
    """Conversations Thoth follows, independent of what any Screen shows."""

    def __init__(self, engines: SessionEngines | None = None) -> None:
        self._engines = engines or OneEngine()
        self._conversations: dict[str, Conversation] = {}

    def keep(self, session: str, conversation: Conversation) -> None:
        conversation.session = session
        conversation.engine = self._engines.engine_of(session)
        conversation.abilities = self._engines.abilities_of(session)
        self._conversations[session] = conversation

    def get(self, session: str) -> Conversation | None:
        return self._conversations.get(session)

    def apply(self, change: Change) -> None:
        conversation = self.get(change.session)
        if conversation is None or isinstance(
            change, AnswerRecorded | ConversationRefreshed
        ):
            return
        if isinstance(change, AdminOpened | AdminClosed):
            self._admin_change(conversation, change)
        elif isinstance(change, FormSubmitting | FormResolved):
            self._form_change(conversation, change)
        else:
            conversation.apply(change)

    @staticmethod
    def _admin_change(
        conversation: Conversation, change: AdminOpened | AdminClosed
    ) -> None:
        if isinstance(change, AdminOpened):
            conversation.needs_password(change.request)
        elif change.expired:
            conversation.password_expired()
        else:
            conversation.password_answered()

    @staticmethod
    def _form_change(
        conversation: Conversation, change: FormSubmitting | FormResolved
    ) -> None:
        if isinstance(change, FormSubmitting):
            conversation.form_submitted(change.form)
        else:
            conversation.form_resolved(change.form, change.why)

    def opened(self, change: AskingChange) -> None:
        match change:
            case Opened(conversation, session):
                self.keep(session, conversation)
            case Sent(turn, message):
                turn.message = message
            case NotSent(turn, error):
                turn.not_sent(error)
            case Queued(conversation, message, text):
                conversation.queued(message, text)

    def all(self) -> dict[str, Conversation]:
        return dict(self._conversations)

    def forget(self, session: str) -> None:
        self._conversations.pop(session, None)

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
from thoth.engine import ModelRef


class LiveConversations:
    """Conversations Thoth follows, independent of what any Screen shows."""

    def __init__(self) -> None:
        self._conversations: dict[str, Conversation] = {}

    def keep(self, session: str, conversation: Conversation) -> None:
        conversation.session = session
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
            case Sent(turn, message, attachments):
                turn.message = message
                turn.attachments = attachments or turn.attachments
            case NotSent(turn, error):
                turn.not_sent(error)
            case Queued(conversation, message, text):
                conversation.queued(message, text)

    def chose(self, session: str, model: ModelRef) -> None:
        if (conversation := self.get(session)) is not None:
            conversation.chose(model)

    def all(self) -> dict[str, Conversation]:
        return dict(self._conversations)

    def forget(self, session: str) -> None:
        self._conversations.pop(session, None)

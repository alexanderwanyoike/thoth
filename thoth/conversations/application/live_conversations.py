from thoth.conversations.domain import (
    AdminClosed,
    AdminOpened,
    AnswerRecorded,
    AskingChange,
    Change,
    Conversation,
    FormResolved,
    FormSubmitting,
    Opened,
)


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
        if conversation is None or isinstance(change, AnswerRecorded):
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
            if (
                conversation.turns
                and (form := conversation.turns[-1].form) is not None
                and form.form == change.form
            ):
                conversation.form_answered()
        elif change.why is not None:
            current = conversation.turns[-1].form if conversation.turns else None
            if current is None or current.form == change.form.form:
                conversation.form_refused(change.form, change.why)
        elif conversation.turns and conversation.turns[-1].form == change.form:
            conversation.form_answered()

    def opened(self, change: AskingChange) -> None:
        if isinstance(change, Opened):
            self.keep(change.session, change.conversation)

    def all(self) -> dict[str, Conversation]:
        return dict(self._conversations)

    def forget(self, session: str) -> None:
        self._conversations.pop(session, None)

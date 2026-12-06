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
        if isinstance(change, AdminOpened):
            conversation.needs_password(change.request)
        elif isinstance(change, AdminClosed):
            if change.expired:
                conversation.password_expired()
            else:
                conversation.password_answered()
        elif isinstance(change, FormSubmitting):
            if (
                conversation.turns
                and (form := conversation.turns[-1].form) is not None
                and form.form == change.form
            ):
                conversation.form_answered()
        elif isinstance(change, FormResolved):
            if change.why is None:
                if conversation.turns and conversation.turns[-1].form == change.form:
                    conversation.form_answered()
            else:
                conversation.form_refused(change.form, change.why)
        else:
            conversation.apply(change)

    def opened(self, change: AskingChange) -> None:
        if isinstance(change, Opened):
            self.keep(change.session, change.conversation)

    def all(self) -> dict[str, Conversation]:
        return dict(self._conversations)

    def forget(self, session: str) -> None:
        self._conversations.pop(session, None)

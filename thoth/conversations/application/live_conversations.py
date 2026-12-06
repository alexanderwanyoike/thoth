from thoth.conversations.domain import (
    AnswerRecorded,
    AskingChange,
    Change,
    Conversation,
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
        if conversation is not None and not isinstance(change, AnswerRecorded):
            conversation.apply(change)

    def opened(self, change: AskingChange) -> None:
        if isinstance(change, Opened):
            self.keep(change.session, change.conversation)

    def all(self) -> dict[str, Conversation]:
        return dict(self._conversations)

    def forget(self, session: str) -> None:
        self._conversations.pop(session, None)

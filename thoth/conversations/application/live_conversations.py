from thoth.conversations.domain import Change, Conversation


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
        if conversation is not None:
            conversation.apply(change)

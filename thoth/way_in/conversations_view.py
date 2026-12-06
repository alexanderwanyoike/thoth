from thoth.conversations import Conversation


class ConversationsView:
    def __init__(self) -> None:
        self._talks: dict[str, Conversation] = {}

    def get(self, session: str) -> Conversation | None:
        return self._talks.get(session)

    def keep(self, talk: Conversation) -> Conversation:
        session = talk.session
        if session is None:
            return talk
        current = self._talks.get(session)
        if current is None or current is talk:
            self._talks[session] = talk
            return talk
        current.folder = talk.folder
        current.turns = talk.turns
        current.model = talk.model
        current.tokens_spent = talk.tokens_spent
        current.waiting = talk.waiting
        return current

    def forget(self, session: str) -> None:
        self._talks.pop(session, None)

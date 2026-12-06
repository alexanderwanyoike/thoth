from collections.abc import Callable
from threading import get_ident

from thoth.conversations import Conversation
from thoth.loop_call import call_on_loop


class ConversationsView:
    def __init__(self, deliver: Callable[[Callable[[], None]], None]) -> None:
        self._talks: dict[str, Conversation] = {}
        self._deliver = deliver
        self._owner = get_ident()

    def _on_owner[T](self, work: Callable[[], T]) -> T:
        return call_on_loop(work, self._deliver, lambda: get_ident() == self._owner)

    def get(self, session: str) -> Conversation | None:
        return self._on_owner(lambda: self._talks.get(session))

    def all(self) -> dict[str, Conversation]:
        return self._on_owner(lambda: dict(self._talks))

    def keep(self, talk: Conversation) -> Conversation:
        return self._on_owner(lambda: self._keep(talk))

    def _keep(self, talk: Conversation) -> Conversation:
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
        self._on_owner(lambda: self._talks.pop(session, None))

    def unqueue(self, session: str, message: str) -> None:
        def remove() -> None:
            if (talk := self._talks.get(session)) is not None:
                talk.unqueued(message)

        self._on_owner(remove)

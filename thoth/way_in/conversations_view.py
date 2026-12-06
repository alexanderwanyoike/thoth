from collections.abc import Callable
from concurrent.futures import Future
from threading import get_ident

from thoth.conversations import Conversation


class ConversationsView:
    def __init__(self, deliver: Callable[[Callable[[], None]], None]) -> None:
        self._talks: dict[str, Conversation] = {}
        self._deliver = deliver
        self._owner = get_ident()

    def _on_owner[T](self, work: Callable[[], T]) -> T:
        if get_ident() == self._owner:
            return work()
        result: Future[T] = Future()

        def complete() -> None:
            try:
                result.set_result(work())
            except Exception as error:
                result.set_exception(error)

        self._deliver(complete)
        return result.result()

    def get(self, session: str) -> Conversation | None:
        return self._on_owner(lambda: self._talks.get(session))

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

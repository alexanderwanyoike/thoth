from collections.abc import Callable
from threading import get_ident

from thoth.conversations import Conversation, Turn
from thoth.engine import (
    Answered,
    Delivered,
    Text,
    ToolCalled,
    ToolFinished,
)
from thoth.loop_call import call_on_loop
from thoth.permissions import Allowed, Refused

type DeltaChange = (
    Text | Answered | ToolCalled | ToolFinished | Allowed | Refused | Delivered
)
DELTA_CHANGES = (
    Text,
    Answered,
    ToolCalled,
    ToolFinished,
    Allowed,
    Refused,
    Delivered,
)


class ConversationsView:
    def __init__(self, deliver: Callable[[Callable[[], None]], None]) -> None:
        self._talks: dict[str, Conversation] = {}
        self._sequences: dict[str, int] = {}
        self._deliver = deliver
        self._owner = get_ident()

    def on_owner[T](self, work: Callable[[], T]) -> T:
        return call_on_loop(work, self._deliver, lambda: get_ident() == self._owner)

    def get(self, session: str) -> Conversation | None:
        return self.on_owner(lambda: self._talks.get(session))

    def all(self) -> dict[str, Conversation]:
        return self.on_owner(lambda: dict(self._talks))

    def keep(self, talk: Conversation) -> Conversation:
        return self.on_owner(lambda: self._keep(talk))

    def _keep(self, talk: Conversation) -> Conversation:
        session = talk.session
        if session is None:
            return talk
        current = self._talks.get(session)
        if current is None or current is talk:
            self._talks[session] = talk
            return talk
        current.folder = talk.folder
        _keep_own_pictures(current.turns, talk.turns)
        current.turns = talk.turns
        current.model = talk.model
        current.tokens_spent = talk.tokens_spent
        current.waiting = talk.waiting
        current.step_ended = talk.step_ended
        current.calls = talk.calls
        return current

    def snapshot(
        self, talk: Conversation, sequence: int
    ) -> tuple[Conversation | None, bool]:
        def apply() -> tuple[Conversation | None, bool]:
            session = talk.session
            if session is None:
                return talk, True
            previous = self._sequences.get(session, -1)
            if sequence < previous or (
                sequence == previous and session not in self._talks
            ):
                return self._talks.get(session), False
            self._sequences[session] = sequence
            return self._keep(talk), True

        return self.on_owner(apply)

    def follow_on(self, change: DeltaChange, sequence: int) -> bool | None:
        """Apply an ordered incremental change to the local copy: True when
        applied, False when already seen, None after a sequence gap."""

        def apply() -> bool | None:
            talk = self._talks.get(change.session)
            previous = self._sequences.get(change.session, -1)
            if talk is not None and sequence <= previous:
                return False
            if talk is None or sequence != previous + 1:
                return None
            talk.apply(change)
            self._sequences[change.session] = sequence
            return True

        return self.on_owner(apply)

    def reset_sequences(self) -> None:
        self.on_owner(self._sequences.clear)

    def forget(self, session: str, sequence: int) -> bool:
        def remove() -> bool:
            if sequence < self._sequences.get(session, -1):
                return False
            self._talks.pop(session, None)
            self._sequences[session] = sequence
            return True

        return self.on_owner(remove)

    def unqueue(self, session: str, message: str) -> None:
        def remove() -> None:
            if (talk := self._talks.get(session)) is not None:
                talk.unqueued(message)

        self.on_owner(remove)


def _keep_own_pictures(mine: list[Turn], theirs: list[Turn]) -> None:
    """The service's turn has no pictures until the question is Sent; the
    asking Screen keeps its own on that turn until then. Only the latest turn
    on each side can be that question, and only while it has no message."""
    if not mine or not theirs:
        return
    own, new = mine[-1], theirs[-1]
    if (
        own.attachments
        and not new.attachments
        and not new.message
        and own.question == new.question
    ):
        new.attachments = own.attachments

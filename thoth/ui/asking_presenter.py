"""Asking, as the Conversation view shows it, decided without GTK."""

from collections.abc import Callable
from functools import partial

from thoth.conversations import (
    AskingChange,
    AskingJobs,
    Conversation,
    NotSent,
    Opened,
    Queued,
    Sent,
    Turn,
)
from thoth.picker import Reference


class AskingPresenter:
    """Decides what asking does, starts each job off the main loop with
    ``run``, and shows what the jobs report on the Conversation."""

    def __init__(
        self,
        jobs: AskingJobs,
        run: Callable[[Callable[[], object]], None],
        on_screen: Callable[[], Conversation],
    ) -> None:
        self._jobs = jobs
        self._run = run
        self._on_screen = on_screen
        self._opening: dict[Conversation, tuple[Turn, list[Callable[[], None]]]] = {}

    def ask(self, text: str, references: tuple[Reference, ...]) -> None:
        conversation = self._on_screen()
        if conversation.busy:
            queue = self._jobs.queue
            self._queue_work(
                conversation, lambda: queue.queue(conversation, text, references)
            )
            return
        turn = conversation.asked(text)
        ask = self._jobs.ask
        if conversation.session is None:
            self._opening[conversation] = (turn, [])
        self._run(lambda: ask.ask(conversation, turn, references))

    def send_now(self, text: str, references: tuple[Reference, ...]) -> None:
        conversation, queue = self._on_screen(), self._jobs.queue
        send = queue.send_now if conversation.session is not None else queue.queue
        self._queue_work(conversation, lambda: send(conversation, text, references))

    def _queue_work(self, conversation: Conversation, work: Callable[[], None]) -> None:
        if conversation in self._opening:
            self._opening[conversation][1].append(work)
        else:
            self._run(work)

    def _opened(self, turn: Turn) -> None:
        for conversation, (first, pending) in list(self._opening.items()):
            if first is turn:
                del self._opening[conversation]
                if conversation.session is not None and pending:
                    self._run(partial(self._send_pending, pending))
                return

    @staticmethod
    def _send_pending(pending: list[Callable[[], None]]) -> None:
        for work in pending:
            work()

    def take_back(self, message: str) -> str:
        """Take a waiting message back; its text, or nothing if it has gone."""
        conversation = self._on_screen()
        session = conversation.session
        text = conversation.unqueued(message)
        if text and session is not None:
            take_back = self._jobs.take_back
            self._run(lambda: take_back.take_back(session, message))
        return text

    def stop(self) -> None:
        session = self._on_screen().session
        self._run(lambda: self._jobs.stop.stop(session))

    def shown(self, change: AskingChange) -> bool:
        """Show the change; whether it settled a question, sent or refused."""
        match change:
            case Opened(conversation, session):
                conversation.session = session
            case Sent(turn, message):
                turn.message = message
                self._opened(turn)
                return True
            case NotSent(turn, error):
                turn.not_sent(error)
                self._opened(turn)
                return True
            case Queued(conversation, message, text):
                conversation.queued(message, text)
        return False

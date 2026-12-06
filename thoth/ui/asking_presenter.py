"""Asking, as the Conversation view shows it, decided without GTK."""

from collections.abc import Callable
from functools import partial

from thoth.conversations import (
    AskingChange,
    AskingJobs,
    Conversation,
    NotSent,
    Opened,
    QuestionRun,
    QuestionSequence,
    Queued,
    Sent,
)
from thoth.picker import Reference


class AskingPresenter:
    """Decides what asking does, starts each job off the main loop with
    ``run``, and shows what the jobs report on the Conversation."""

    def __init__(
        self,
        jobs: AskingJobs,
        run: QuestionRun,
        on_screen: Callable[[], Conversation],
        failed: Callable[[Exception], None],
        release: Callable[[Conversation], None],
    ) -> None:
        self._jobs = jobs
        self._run = run
        self._on_screen = on_screen
        self._release = release
        self._sequence = QuestionSequence(run, failed, self._settled)

    def ask(self, text: str, references: tuple[Reference, ...]) -> None:
        conversation = self._on_screen()
        if conversation.busy:
            self._sequence.submit(
                conversation, lambda: self._queued_work(conversation, text, references)
            )
            return
        self._sequence.submit(
            conversation, lambda: self._ask_work(conversation, text, references)
        )

    def _ask_work(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> Callable[[], None]:
        turn = conversation.asked(text)
        return partial(self._jobs.ask.ask, conversation, turn, references)

    def _queued_work(
        self,
        conversation: Conversation,
        text: str,
        references: tuple[Reference, ...],
        *,
        now: bool = False,
    ) -> Callable[[], None]:
        if conversation.session is None or not conversation.busy:
            return self._ask_work(conversation, text, references)
        queue = self._jobs.queue
        send = queue.send_now if now else queue.queue
        return partial(send, conversation, text, references)

    def send_now(self, text: str, references: tuple[Reference, ...]) -> None:
        conversation = self._on_screen()
        now = conversation.session is not None
        self._sequence.submit(
            conversation,
            lambda: self._queued_work(conversation, text, references, now=now),
        )

    def waiting(self, conversation: Conversation) -> bool:
        return self._sequence.waiting(conversation)

    def working(self, conversation: Conversation) -> bool:
        return self._sequence.working(conversation) or bool(conversation.waiting)

    def _settled(self, conversation: Conversation) -> None:
        if not (conversation.busy or self.working(conversation)):
            self._release(conversation)

    def take_back(self, message: str) -> str:
        """Take a waiting message back; its text, or nothing if it has gone."""
        conversation = self._on_screen()
        session = conversation.session
        text = conversation.unqueued(message)
        if text and session is not None:
            take_back = self._jobs.take_back
            self._run(
                lambda: take_back.take_back(session, message), lambda _result: None
            )
        return text

    def stop(self) -> None:
        conversation = self._on_screen()
        self._run(
            lambda: self._jobs.stop.stop(conversation.session), lambda _result: None
        )

    def shown(self, change: AskingChange) -> bool:
        """Show the change; whether it settled a question, sent or refused."""
        match change:
            case Opened(conversation, session):
                conversation.session = session
            case Sent(turn, message):
                turn.message = message
                return True
            case NotSent(turn, error):
                turn.not_sent(error)
                return True
            case Queued(conversation, message, text):
                conversation.queued(message, text)
        return False

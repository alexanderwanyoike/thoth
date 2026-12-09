"""Asking, as the Conversation view shows it, decided without GTK."""

from collections.abc import Callable
from functools import partial

from thoth.conversations import (
    AskingChange,
    Conversation,
    NotSent,
    Sent,
)
from thoth.picker import Reference
from thoth.ui.question_sequence import QuestionRun, QuestionSequence
from thoth.way_in import AskingClient


class AskingPresenter:
    """Decides what asking does, starts each job off the main loop with
    ``run``, and shows what the jobs report on the Conversation."""

    def __init__(
        self,
        client: AskingClient,
        run: QuestionRun,
        on_screen: Callable[[], Conversation],
        failed: Callable[[Exception], None],
    ) -> None:
        self._client = client
        self._run = run
        self._on_screen = on_screen
        self._sequence = QuestionSequence(run, failed)

    def ask(self, text: str, references: tuple[Reference, ...]) -> None:
        conversation = self._on_screen()
        self._sequence.submit(
            conversation, lambda: self._queued_work(conversation, text, references)
        )

    def _ask_work(
        self, conversation: Conversation, text: str, references: tuple[Reference, ...]
    ) -> Callable[[], None]:
        turn = conversation.asked(text)
        return partial(self._client.ask, conversation, turn, references)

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
        send = self._client.send_now if now else self._client.queue
        return partial(send, conversation, text, references)

    def send_now(self, text: str, references: tuple[Reference, ...]) -> None:
        conversation = self._on_screen()
        self._sequence.submit(
            conversation,
            lambda: self._queued_work(conversation, text, references, now=True),
        )

    def waiting(self, conversation: Conversation) -> bool:
        return self._sequence.waiting(conversation)

    def working(self, conversation: Conversation) -> bool:
        return self._sequence.working(conversation) or bool(conversation.waiting)

    def take_back(self, message: str) -> str:
        """Take a waiting message back; its text, or nothing if it has gone."""
        conversation = self._on_screen()
        session = conversation.session
        text = conversation.unqueued(message)
        if text and session is not None:
            self._run(
                lambda: self._client.take_back(session, message), lambda _result: None
            )
        return text

    def stop(self) -> None:
        conversation = self._on_screen()
        if self._sequence.working(conversation) and not _sent(conversation):
            # Its question is still on its way: stop once the Engine has it.
            self._sequence.submit(
                conversation, lambda: lambda: self._client.stop(conversation.session)
            )
            return
        self._run(lambda: self._client.stop(conversation.session), lambda _result: None)

    def shown(self, change: AskingChange) -> bool:
        """Show the change; whether it settled a question, sent or refused."""
        return isinstance(change, Sent | NotSent)


def _sent(conversation: Conversation) -> bool:
    return (
        conversation.session is not None
        and bool(conversation.turns)
        and bool(conversation.turns[-1].message)
    )

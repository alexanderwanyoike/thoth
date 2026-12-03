"""Asking, as the Conversation view shows it, decided without GTK."""

from collections.abc import Callable

from thoth.conversation import Conversation, State
from thoth.conversations import AskingChange, AskingJobs, NotSent, Queued, Sent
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

    def ask(self, text: str, references: tuple[Reference, ...]) -> None:
        conversation = self._on_screen()
        if conversation.busy:
            queue = self._jobs.queue
            self._run(lambda: queue.queue(conversation, text, references))
            return
        turn = conversation.asked(text)
        ask = self._jobs.ask
        self._run(lambda: ask.ask(turn, text, references))

    def send_now(self, text: str, references: tuple[Reference, ...]) -> None:
        conversation, send_now = self._on_screen(), self._jobs.send_now
        self._run(lambda: send_now.send_now(conversation, text, references))

    def take_back(self, message: str) -> str:
        """Take a waiting message back; its text, or nothing if it has gone."""
        text = self._on_screen().unqueued(message)
        if text:
            take_back = self._jobs.take_back
            self._run(lambda: take_back.take_back(message))
        return text

    def stop(self) -> None:
        self._run(self._jobs.stop.stop)

    def shown(self, change: AskingChange) -> bool:
        """Show the change; whether it settled a question, sent or refused."""
        match change:
            case Sent(turn, message):
                turn.message = message
                return True
            case NotSent(error):
                turns = self._on_screen().turns
                if turns:
                    turns[-1].state, turns[-1].error = State.FAILED, error
                return True
            case Queued(conversation, message, text):
                conversation.queued(message, text)
        return False

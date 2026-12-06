from collections import deque
from collections.abc import Callable

from thoth.conversations.domain import Conversation

type QuestionWork = Callable[[], Callable[[], None]]

type QuestionRun = Callable[
    [Callable[[], Exception | None], Callable[[Exception | None], None]], None
]


class QuestionSequence:
    """Send each Conversation's questions in order, including its first."""

    def __init__(
        self,
        run: QuestionRun,
        failed: Callable[[Exception], None],
        settled: Callable[[Conversation], None],
    ) -> None:
        self._run = run
        self._failed = failed
        self._settled = settled
        self._pending: dict[Conversation, deque[QuestionWork]] = {}

    def submit(self, conversation: Conversation, work: QuestionWork) -> None:
        if conversation in self._pending:
            self._pending[conversation].append(work)
            return
        self._pending[conversation] = deque([work])
        self._next(conversation)

    def waiting(self, conversation: Conversation) -> bool:
        return bool(self._pending.get(conversation))

    def working(self, conversation: Conversation) -> bool:
        return conversation in self._pending

    def _next(self, conversation: Conversation) -> None:
        pending = self._pending[conversation]
        if not pending:
            del self._pending[conversation]
            self._settled(conversation)
            return
        work = pending.popleft()()

        def attempt() -> Exception | None:
            try:
                work()
            except Exception as error:
                return error
            return None

        def completed(error: Exception | None) -> None:
            if error is not None:
                self._failed(error)
            self._next(conversation)

        self._run(attempt, completed)

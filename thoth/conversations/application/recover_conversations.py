from collections.abc import Callable

from thoth.conversations.domain import Conversation
from thoth.engine import Past, PastTurn
from thoth.loop_call import LoopCall


class RecoverConversations:
    def __init__(
        self,
        sessions: Callable[[], list[Past]],
        resume: Callable[[str], list[PastTurn]],
        live: Callable[[str], Conversation | None],
        keep: Callable[[str, list[PastTurn]], Conversation],
        on_main: LoopCall,
    ) -> None:
        self._sessions = sessions
        self._resume = resume
        self._live = live
        self._keep = keep
        self._on_main = on_main

    def restore(self) -> None:
        for past in self._sessions():
            self._restore(past.session)

    def _restore(self, session: str) -> None:
        if self._on_main(lambda: self._live(session)) is None:
            turns = self._resume(session)
            self._on_main(lambda: self._keep(session, turns))

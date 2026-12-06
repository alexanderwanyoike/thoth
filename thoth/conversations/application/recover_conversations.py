from collections.abc import Callable, Iterable

from osiris.platform import HttpError

from thoth.conversations.domain import Conversation
from thoth.engine import Event, Failed, Finished, Past, PastTurn, Stopped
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
        self._restored: dict[str, str] = {}

    def restore(self) -> None:
        self.restore_sessions(past.session for past in self._sessions())

    def restore_sessions(self, sessions: Iterable[str]) -> None:
        for session in sessions:
            try:
                self._restore(session)
            except HttpError as error:
                if error.status != 404:
                    raise

    def _restore(self, session: str) -> None:
        if self._on_main(lambda: self._live(session)) is None:
            turns = self._resume(session)
            self._on_main(lambda: self._keep(session, turns))
            if turns:
                self._restored[session] = turns[-1].message

    def reconcile_ending(self, event: Event) -> None:
        if not isinstance(event, Finished | Stopped | Failed):
            return
        session = event.session
        message = self._restored.pop(session, None)
        if message is None or not self._on_main(
            lambda: self._matches(session, message)
        ):
            return
        past = self._resume(session)
        if past and past[-1].message == message:
            self._on_main(lambda: self._replace_answer(session, message, past[-1]))

    def _matches(self, session: str, message: str) -> bool:
        talk = self._live(session)
        return bool(talk and talk.turns and talk.turns[-1].message == message)

    def _replace_answer(self, session: str, message: str, past: PastTurn) -> None:
        talk = self._live(session)
        if talk is not None and talk.turns and talk.turns[-1].message == message:
            talk.turns[-1].answer = past.answer

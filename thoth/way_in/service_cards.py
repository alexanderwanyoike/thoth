from collections.abc import Callable, Mapping

from thoth.conversations import Turn
from thoth.engine import FormAnswer
from thoth.glib_loop import call_on_main_loop
from thoth.permissions import Answer
from thoth.way_in.cards_client import CardAnswerConflict
from thoth.way_in.client import Client
from thoth.way_in.remote_error import CARD_ALREADY_ANSWERED
from thoth.way_in.rpc_message import RpcFailure

type CardKey = tuple[str, str, str]


def already_answered() -> RpcFailure:
    return RpcFailure(CARD_ALREADY_ANSWERED, "answered on another screen")


class ServiceCards:
    def __init__(self, client: Client) -> None:
        self._client = client
        self._claimed: set[CardKey] = set()

    def _current(self, session: str) -> Turn | None:
        talk = self._client.conversation(session)
        return talk.turns[-1] if talk is not None and talk.turns else None

    def _claim[T](
        self,
        key: CardKey,
        find: Callable[[Turn], T | None],
        identity: Callable[[T], str],
    ) -> T | None:
        session, request, _kind = key
        turn = self._current(session)
        card = find(turn) if turn is not None else None
        if key in self._claimed or card is None or identity(card) != request:
            return None
        self._claimed.add(key)
        return card

    def _answer[T, R](
        self,
        key: CardKey,
        find: Callable[[Turn], T | None],
        identity: Callable[[T], str],
        work: Callable[[T], R | CardAnswerConflict],
    ) -> R | RpcFailure:
        card = call_on_main_loop(lambda: self._claim(key, find, identity))
        if card is None:
            return already_answered()
        try:
            result = work(card)
            return (
                already_answered() if isinstance(result, CardAnswerConflict) else result
            )
        finally:
            call_on_main_loop(lambda: self._claimed.discard(key))

    def approval(
        self, session: str, request: str, answer: Answer, reply: str
    ) -> RpcFailure | None:
        return self._answer(
            (session, request, "approval"),
            lambda turn: turn.asking,
            lambda card: card.request,
            lambda card: self._client.cards.answer_approval(card, answer, reply),
        )

    def form(
        self, session: str, form_id: str, answers: Mapping[str, FormAnswer]
    ) -> str | RpcFailure | None:
        return self._answer(
            (session, form_id, "form"),
            lambda turn: turn.form,
            lambda card: card.form,
            lambda card: self._client.cards.answer_form(card, answers),
        )

    def admin(
        self, session: str, password: str | None, request: str
    ) -> RpcFailure | None:
        turn = self._current(session)
        if turn is None or turn.admin is None or turn.admin.request_id != request:
            return already_answered()
        result = self._client.cards.answer_admin(session, password, request_id=request)
        return already_answered() if isinstance(result, CardAnswerConflict) else None

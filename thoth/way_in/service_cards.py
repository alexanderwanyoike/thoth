from collections.abc import Mapping

from thoth.conversations import Turn
from thoth.engine import FormAnswer, FormAsked
from thoth.glib_loop import call_on_main_loop
from thoth.permissions import Answer, Asking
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

    def _approval(self, key: CardKey) -> Asking | None:
        session, request, _kind = key
        turn = self._current(session)
        asking = turn.asking if turn is not None else None
        if key in self._claimed or asking is None or asking.request != request:
            return None
        self._claimed.add(key)
        return asking

    def approval(
        self, session: str, request: str, answer: Answer, reply: str
    ) -> RpcFailure | None:
        key = (session, request, "approval")
        asking = call_on_main_loop(lambda: self._approval(key))
        if asking is None:
            return already_answered()
        try:
            self._client.cards.answer_approval(asking, answer, reply)
        finally:
            call_on_main_loop(lambda: self._claimed.discard(key))
        return None

    def _form(self, key: CardKey) -> FormAsked | None:
        session, form_id, _kind = key
        turn = self._current(session)
        form = turn.form if turn is not None else None
        if key in self._claimed or form is None or form.form != form_id:
            return None
        self._claimed.add(key)
        return form

    def form(
        self, session: str, form_id: str, answers: Mapping[str, FormAnswer]
    ) -> str | RpcFailure | None:
        key = (session, form_id, "form")
        form = call_on_main_loop(lambda: self._form(key))
        if form is None:
            return already_answered()
        try:
            return self._client.cards.answer_form(form, answers)
        finally:
            call_on_main_loop(lambda: self._claimed.discard(key))

    def admin(
        self, session: str, password: str | None, request: str
    ) -> RpcFailure | None:
        turn = self._current(session)
        if turn is None or turn.admin is None or turn.admin.request_id != request:
            return already_answered()
        self._client.cards.answer_admin(session, password, request_id=request)
        return None

from collections.abc import Mapping

from thoth.conversations import Turn
from thoth.engine import FormAnswer
from thoth.glib_loop import call_on_main_loop
from thoth.permissions import Answer
from thoth.way_in.client import Client
from thoth.way_in.rpc_message import RpcFailure


class ServiceCards:
    def __init__(self, client: Client) -> None:
        self._client = client

    def _current(self, session: str) -> Turn | None:
        talk = self._client.conversation(session)
        return talk.turns[-1] if talk is not None and talk.turns else None

    def approval(
        self, session: str, request: str, answer: Answer, reply: str
    ) -> RpcFailure | None:
        asking = call_on_main_loop(
            lambda: (
                turn.asking if (turn := self._current(session)) is not None else None
            )
        )
        if asking is None or asking.request != request:
            return RpcFailure(-32004, "Card is no longer waiting")
        self._client.cards.answer_approval(asking, answer, reply)
        return None

    def form(
        self, session: str, form_id: str, answers: Mapping[str, FormAnswer]
    ) -> str | RpcFailure | None:
        form = call_on_main_loop(
            lambda: turn.form if (turn := self._current(session)) is not None else None
        )
        if form is None or form.form != form_id:
            return RpcFailure(-32004, "Card is no longer waiting")
        return self._client.cards.answer_form(form, answers)

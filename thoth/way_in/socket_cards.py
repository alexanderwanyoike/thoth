from collections.abc import Mapping
from typing import cast

from thoth.engine import FormAnswer, FormAsked
from thoth.permissions import Answer, Asking
from thoth.way_in.cards_client import CardAnswerConflict
from thoth.way_in.remote_error import CARD_ALREADY_ANSWERED, RemoteError
from thoth.way_in.socket_area import SocketArea


class SocketCards(SocketArea):
    def _answer(self, method: str, *args: object) -> object:
        try:
            return self._call(method, *args)
        except RemoteError as error:
            if error.code == CARD_ALREADY_ANSWERED:
                return CardAnswerConflict(str(error))
            raise

    def answer_approval(
        self, asking: Asking, answer: Answer, reply: str
    ) -> CardAnswerConflict | None:
        return cast(
            CardAnswerConflict | None,
            self._answer(
                "cards.answer_approval", asking.session, asking.request, answer, reply
            ),
        )

    def answer_form(
        self, form: FormAsked, answers: Mapping[str, FormAnswer]
    ) -> str | CardAnswerConflict | None:
        return cast(
            str | CardAnswerConflict | None,
            self._answer("cards.answer_form", form.session, form.form, dict(answers)),
        )

    def answer_admin(
        self, session: str, password: str | None, request_id: str
    ) -> CardAnswerConflict | None:
        return cast(
            CardAnswerConflict | None,
            self._answer("cards.answer_admin", session, password, request_id),
        )

    def expire_admin(self, session: str) -> bool:
        return cast(bool, self._call("cards.expire_admin", session))

    def restore_waiting(self, session: str) -> None:
        self._call("cards.restore_waiting", session)

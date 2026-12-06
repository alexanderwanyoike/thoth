from collections.abc import Mapping
from typing import Protocol

from thoth.engine import FormAnswer, FormAsked
from thoth.permissions import Answer, Asking


class CardAnswerConflict(Exception):
    pass


class CardsClient(Protocol):
    def answer_approval(self, asking: Asking, answer: Answer, reply: str) -> None: ...

    def answer_form(
        self, form: FormAsked, answers: Mapping[str, FormAnswer]
    ) -> str | None: ...

    def answer_admin(
        self, session: str, password: str | None, request_id: str | None = None
    ) -> None: ...

    def expire_admin(self, session: str) -> bool: ...

    def restore_waiting(self, session: str) -> None: ...

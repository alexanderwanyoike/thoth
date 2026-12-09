from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from thoth.engine import FormAnswer, FormAsked
from thoth.permissions import Answer, Asking


@dataclass(frozen=True)
class CardAnswerConflict:
    message: str = "answered on another screen"


class CardsClient(Protocol):
    def answer_approval(
        self, asking: Asking, answer: Answer, reply: str
    ) -> CardAnswerConflict | None: ...

    def answer_form(
        self, form: FormAsked, answers: Mapping[str, FormAnswer]
    ) -> str | CardAnswerConflict | None: ...

    def answer_admin(
        self, session: str, password: str | None, request_id: str
    ) -> CardAnswerConflict | None: ...

    def expire_admin(self, session: str) -> bool: ...

    def restore_waiting(self, session: str) -> None: ...

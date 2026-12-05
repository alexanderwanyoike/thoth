from collections.abc import Mapping

from thoth.engine import FormAnswer, FormAsked
from thoth.permissions.ports import AnswersForms


class AnswerForm:
    def __init__(self, harness: AnswersForms) -> None:
        self._harness = harness

    def answer(self, form: FormAsked, answers: Mapping[str, FormAnswer]) -> str | None:
        """Why the Engine would not take the answers, or None when it did."""
        return self._harness.answer_form(form.session, form.form, answers)

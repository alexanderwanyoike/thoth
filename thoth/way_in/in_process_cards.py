from collections.abc import Callable, Mapping

from thoth.conversations import Change, FormResolved
from thoth.engine import FormAnswer, FormAsked
from thoth.permissions import AdminRequests, Answer, AnswerApproval, AnswerForm, Asking


class InProcessCards:
    def __init__(
        self,
        approval: AnswerApproval,
        form: AnswerForm,
        admin: AdminRequests,
        restore: Callable[[str], None],
        report: Callable[[Change], None],
    ) -> None:
        self._approval = approval
        self._form = form
        self._admin = admin
        self._restore = restore
        self._report = report

    def answer_approval(self, asking: Asking, answer: Answer, reply: str) -> None:
        decision = self._approval.answer(asking, answer, reply)
        if decision is not None:
            self._report(decision)

    def answer_form(
        self, form: FormAsked, answers: Mapping[str, FormAnswer]
    ) -> str | None:
        why = self._form.answer(form, answers)
        self._report(FormResolved(form, why))
        return why

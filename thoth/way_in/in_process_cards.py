from collections.abc import Callable

from thoth.conversations import Change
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

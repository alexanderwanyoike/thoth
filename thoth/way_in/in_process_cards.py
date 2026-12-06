from collections.abc import Callable, Mapping

from thoth.conversations import AdminClosed, Change, FormResolved, FormSubmitting
from thoth.engine import Failed, Finished, FormAnswer, FormAsked, Stopped
from thoth.permissions import (
    AdminOutcome,
    AdminRequests,
    Answer,
    AnswerApproval,
    AnswerForm,
    Asking,
)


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
        self._report(FormSubmitting(form.session, form.form))
        why = self._form.answer(form, answers)
        self._report(FormResolved(form, why))
        return why

    def answer_admin(
        self, session: str, password: str | None, request_id: str | None = None
    ) -> None:
        outcome = (
            self._admin.answer(session, password, request_id)
            if request_id is not None
            else self._admin.answer(session, password)
        )
        if outcome is not AdminOutcome.MISSING:
            self._report(AdminClosed(session, outcome is AdminOutcome.EXPIRED))

    def expire_admin(self, session: str) -> bool:
        expired = self._admin.expire(session)
        if expired:
            self._report(AdminClosed(session, True))
        return expired

    def restore_waiting(self, session: str) -> None:
        self._restore(session)

    def ended(self, change: Change) -> None:
        if isinstance(change, Finished | Stopped | Failed):
            self.answer_admin(change.session, None)

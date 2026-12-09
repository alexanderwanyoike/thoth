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
from thoth.way_in.cards_client import CardAnswerConflict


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

    def answer_approval(
        self, asking: Asking, answer: Answer, reply: str
    ) -> CardAnswerConflict | None:
        decision = self._approval.answer(asking, answer, reply)
        if decision is None:
            return CardAnswerConflict()
        self._report(decision)
        if self._approval.needs_restore(asking):
            self._restore(asking.session)
        return None

    def answer_form(
        self, form: FormAsked, answers: Mapping[str, FormAnswer]
    ) -> str | None:
        self._report(FormSubmitting(form.session, form.form))
        try:
            why = self._form.answer(form, answers)
        # The Engine may have taken it before the reply failed: the card
        # comes back only if the Engine still waits on it.
        except Exception as error:
            self._report(FormResolved(form, None))
            self._restore(form.session)
            return str(error) or type(error).__name__
        self._report(FormResolved(form, why))
        return why

    def answer_admin(
        self, session: str, password: str | None, request_id: str
    ) -> CardAnswerConflict | None:
        return (
            None
            if self._complete_admin(session, password, request_id)
            else CardAnswerConflict()
        )

    def _complete_admin(
        self, session: str, password: str | None, request_id: str | None
    ) -> bool:
        outcome = self._admin.answer(session, password, request_id)
        if outcome is AdminOutcome.MISSING:
            return False
        self._report(AdminClosed(session, outcome is AdminOutcome.EXPIRED))
        return True

    def expire_admin(self, session: str) -> bool:
        if not self._admin.sudo_waits(session) and self._complete_admin(
            session, None, None
        ):
            return True
        expired = self._admin.expire(session)
        if expired:
            self._report(AdminClosed(session, True))
        return expired

    def restore_waiting(self, session: str) -> None:
        self._restore(session)

    def ended(self, change: Change) -> None:
        if isinstance(
            change, Finished | Stopped | Failed
        ) and not self._admin.sudo_waits(change.session):
            self._complete_admin(change.session, None, None)

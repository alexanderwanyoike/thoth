from thoth.permissions.domain import Answer, Asking, Decision
from thoth.permissions.ports import AnswersRequests, Logs


class AnswerApproval:
    def __init__(self, harness: AnswersRequests, log: Logs) -> None:
        self._harness = harness
        self._log = log

    def answer(self, asking: Asking, answer: Answer, reply: str) -> Decision | None:
        decision = self._harness.answer(asking.session, asking.request, answer, reply)
        if decision is not None:
            self._log.write(
                "replied",
                session=asking.session,
                action=asking.action,
                resources=list(asking.resources),
                answer=answer.value,
                **({"reply": reply} if reply else {}),
            )
        return decision

    def needs_restore(self, asking: Asking) -> bool:
        return self._harness.reply_failed(asking.session, asking.request)

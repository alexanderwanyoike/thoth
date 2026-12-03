from thoth.permissions.domain import Answer, Asking, Decision
from thoth.permissions.ports import AnswersRequests


class AnswerApproval:
    def __init__(self, harness: AnswersRequests) -> None:
        self._harness = harness

    def answer(self, asking: Asking, answer: Answer, reply: str) -> Decision | None:
        return self._harness.answer(asking.session, asking.request, answer, reply)

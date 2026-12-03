"""Answering an approval card and a form are use cases in permissions, over
the Harness that passes the answer to the Engine."""

from __future__ import annotations

from thoth.permissions import Allowed, Answer, AnswerApproval, Asking

ASKING = Asking("ses_1", "per_1", "shell", ("ls /etc",), "call_1")


class Harness:
    def __init__(self) -> None:
        self.answered: list[tuple[str, str, Answer, str]] = []

    def answer(
        self, session: str, request: str, answer: Answer, reply: str = ""
    ) -> Allowed | None:
        self.answered.append((session, request, answer, reply))
        return Allowed(session, "shell", ("ls /etc",), "call_1")


def test_answering_an_approval_passes_the_answer_and_gives_the_decision() -> None:
    harness = Harness()

    decision = AnswerApproval(harness).answer(ASKING, Answer.ONCE, "")

    assert harness.answered == [("ses_1", "per_1", Answer.ONCE, "")]
    assert decision == Allowed("ses_1", "shell", ("ls /etc",), "call_1")

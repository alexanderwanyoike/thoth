"""Answering an approval card and a form are use cases in permissions, over
the Harness that passes the answer to the Engine."""

from __future__ import annotations

from thoth.engine import Action, FormAnswer, FormAsked
from thoth.permissions import Allowed, Answer, AnswerApproval, AnswerForm, Asking

ASKING = Asking("ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1")


class Harness:
    def __init__(self) -> None:
        self.answered: list[tuple[str, str, Answer, str]] = []

    def answer(
        self, session: str, request: str, answer: Answer, reply: str = ""
    ) -> Allowed | None:
        self.answered.append((session, request, answer, reply))
        return Allowed(session, Action.COMMAND, ("ls /etc",), "call_1")


def test_answering_an_approval_passes_the_answer_and_gives_the_decision() -> None:
    harness = Harness()

    decision = AnswerApproval(harness).answer(ASKING, Answer.ONCE, "")

    assert harness.answered == [("ses_1", "per_1", Answer.ONCE, "")]
    assert decision == Allowed("ses_1", Action.COMMAND, ("ls /etc",), "call_1")


class Forms:
    def __init__(self, refused: str | None = None) -> None:
        self.refused = refused
        self.answered: list[tuple[str, str, dict[str, FormAnswer]]] = []

    def answer_form(
        self, session: str, form: str, answers: dict[str, FormAnswer]
    ) -> str | None:
        self.answered.append((session, form, answers))
        return self.refused


def test_answering_a_form_passes_the_answers_on() -> None:
    harness = Forms()
    form = FormAsked("ses_1", "que_1", ())

    why = AnswerForm(harness).answer(form, {"color": "blue"})

    assert harness.answered == [("ses_1", "que_1", {"color": "blue"})]
    assert why is None


def test_a_form_the_engine_refuses_says_why() -> None:
    form = FormAsked("ses_1", "que_1", ())

    assert AnswerForm(Forms("gone")).answer(form, {}) == "gone"

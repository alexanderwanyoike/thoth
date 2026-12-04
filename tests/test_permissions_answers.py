"""Answering an approval card and a form are use cases in permissions, over
the Harness that passes the answer to the Engine."""

from __future__ import annotations

import pytest

from thoth.engine import Action, FormAnswer, FormAsked
from thoth.permissions import Allowed, Answer, AnswerApproval, AnswerForm, Asking

ASKING = Asking("ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1")


class Harness:
    def __init__(self, *, waiting: bool = True) -> None:
        self.answered: list[tuple[str, str, Answer, str]] = []
        self._waiting = waiting

    def answer(
        self, session: str, request: str, answer: Answer, reply: str = ""
    ) -> Allowed | None:
        self.answered.append((session, request, answer, reply))
        if not self._waiting:
            return None
        return Allowed(session, Action.COMMAND, ("ls /etc",), "call_1")


class Log:
    def __init__(self) -> None:
        self.written: list[tuple[str, dict[str, object]]] = []

    def write(self, kind: str, **fields: object) -> None:
        self.written.append((kind, fields))


def test_answering_an_approval_passes_the_answer_and_gives_the_decision() -> None:
    harness = Harness()

    decision = AnswerApproval(harness, Log()).answer(ASKING, Answer.ONCE, "")

    assert harness.answered == [("ses_1", "per_1", Answer.ONCE, "")]
    assert decision == Allowed("ses_1", Action.COMMAND, ("ls /etc",), "call_1")


@pytest.mark.parametrize(
    ("answer", "reply", "logged"),
    [
        (Answer.ONCE, "", {"answer": "once"}),
        (Answer.ALWAYS, "", {"answer": "always"}),
        (Answer.DENY, "", {"answer": "deny"}),
        (
            Answer.ONCE,
            "Look in /etc/osiris only",
            {"answer": "once", "reply": "Look in /etc/osiris only"},
        ),
    ],
)
def test_the_persons_answer_is_logged_in_their_words(
    answer: Answer, reply: str, logged: dict[str, object]
) -> None:
    log = Log()

    AnswerApproval(Harness(), log).answer(ASKING, answer, reply)

    assert log.written == [
        (
            "replied",
            {
                "session": "ses_1",
                "action": Action.COMMAND,
                "resources": ["ls /etc"],
                **logged,
            },
        )
    ]


def test_an_answer_to_a_card_nothing_waits_on_is_not_logged() -> None:
    log = Log()

    AnswerApproval(Harness(waiting=False), log).answer(ASKING, Answer.ONCE, "")

    assert log.written == []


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

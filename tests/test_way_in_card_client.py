from types import SimpleNamespace

from thoth.permissions import Allowed, Answer, Asking
from thoth.way_in.in_process_cards import InProcessCards


def test_approval_answer_through_the_client_reports_the_closed_card() -> None:
    asked = Asking("ses_1", "request_1", "read", ("notes",), "call_1")
    allowed = Allowed("ses_1", "read", ("notes",), "call_1")
    answers, reports = [], []

    def answer(request, given, reply):
        answers.append((request, given, reply))
        return allowed

    cards = InProcessCards(
        SimpleNamespace(answer=answer),
        SimpleNamespace(),
        SimpleNamespace(),
        lambda _: None,
        reports.append,
    )
    cards.answer_approval(asked, Answer.ONCE, "")

    assert answers == [(asked, Answer.ONCE, "")]
    assert reports == [allowed]


def test_form_answer_reports_success_or_refusal_through_the_client() -> None:
    from thoth.conversations import FormResolved
    from thoth.engine import FormAsked, FormField

    form = FormAsked("ses_1", "form", (FormField("name", "Name", "Which?"),))
    reports = []
    replies = []

    def answer(request, answers):
        replies.append((request, answers))
        return None if len(replies) == 1 else "not sent"

    cards = InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(answer=answer),
        SimpleNamespace(),
        lambda _: None,
        reports.append,
    )
    assert cards.answer_form(form, {"name": "timer"}) is None
    assert cards.answer_form(form, {"name": "clock"}) == "not sent"
    assert reports == [FormResolved(form, None), FormResolved(form, "not sent")]

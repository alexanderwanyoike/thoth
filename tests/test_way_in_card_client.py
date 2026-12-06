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

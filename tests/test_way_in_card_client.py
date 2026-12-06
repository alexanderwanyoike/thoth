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


def test_admin_answer_through_the_client_reports_only_its_outcome() -> None:
    from thoth.conversations import AdminClosed
    from thoth.permissions import AdminOutcome

    reports, answers = [], []
    outcomes = iter((AdminOutcome.ANSWERED, AdminOutcome.EXPIRED, AdminOutcome.MISSING))

    def answer(session, password):
        answers.append((session, password))
        return next(outcomes)

    cards = InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(),
        SimpleNamespace(answer=answer),
        lambda _: None,
        reports.append,
    )
    cards.answer_admin("ses_1", "test password")
    cards.answer_admin("ses_2", None)
    cards.answer_admin("ses_3", None)
    assert answers == [("ses_1", "test password"), ("ses_2", None), ("ses_3", None)]
    assert reports == [AdminClosed("ses_1", False), AdminClosed("ses_2", True)]


def test_expiring_an_admin_card_through_the_client_reports_the_close() -> None:
    from thoth.conversations import AdminClosed

    reports = []
    outcomes = iter((False, True))
    cards = InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(),
        SimpleNamespace(expire=lambda _: next(outcomes)),
        lambda _: None,
        reports.append,
    )
    assert not cards.expire_admin("ses_1")
    assert cards.expire_admin("ses_1")
    assert reports == [AdminClosed("ses_1", True)]


def test_restore_waiting_uses_the_client() -> None:
    restored = []
    cards = InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(),
        SimpleNamespace(),
        restored.append,
        lambda _: None,
    )
    cards.restore_waiting("ses_1")
    assert restored == ["ses_1"]

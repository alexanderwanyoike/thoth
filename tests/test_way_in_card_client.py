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
        SimpleNamespace(answer=answer, needs_restore=lambda _: False),
        SimpleNamespace(),
        SimpleNamespace(),
        lambda _: None,
        reports.append,
    )
    cards.answer_approval(asked, Answer.ONCE, "")

    assert answers == [(asked, Answer.ONCE, "")]
    assert reports == [allowed]


def test_form_answer_reports_success_or_refusal_through_the_client() -> None:
    from thoth.conversations import FormResolved, FormSubmitting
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
    assert reports == [
        FormSubmitting("ses_1", "form"),
        FormResolved(form, None),
        FormSubmitting("ses_1", "form"),
        FormResolved(form, "not sent"),
    ]


def test_admin_answer_through_the_client_reports_only_its_outcome() -> None:
    from thoth.conversations import AdminClosed
    from thoth.permissions import AdminOutcome

    reports, answers = [], []
    outcomes = iter((AdminOutcome.ANSWERED, AdminOutcome.EXPIRED, AdminOutcome.MISSING))

    def answer(session, password, request_id):
        answers.append((session, password, request_id))
        return next(outcomes)

    cards = InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(),
        SimpleNamespace(answer=answer),
        lambda _: None,
        reports.append,
    )
    cards.answer_admin("ses_1", "test password", "request1")
    cards.answer_admin("ses_2", None, "request2")
    cards.answer_admin("ses_3", None, "request3")
    assert answers == [
        ("ses_1", "test password", "request1"),
        ("ses_2", None, "request2"),
        ("ses_3", None, "request3"),
    ]
    assert reports == [AdminClosed("ses_1", False), AdminClosed("ses_2", True)]


def test_expiring_an_admin_card_through_the_client_reports_the_close() -> None:
    from thoth.conversations import AdminClosed

    reports = []
    outcomes = iter((False, True))
    cards = InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(),
        SimpleNamespace(
            expire=lambda _: next(outcomes), sudo_waits=lambda _session: True
        ),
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


def test_the_local_admin_ingress_reports_an_open_card() -> None:
    from thoth.conversations import AdminOpened
    from thoth.permissions import AdminRequest, Show
    from thoth.way_in.admin_ingress import AdminIngress

    reports = []
    request = AdminRequest(("test",), expires_at=200.0)
    ingress = AdminIngress(
        SimpleNamespace(ask=lambda *_args, **_kwargs: Show(request, "ses_1")),
        reports.append,
    )
    ingress.ask(1, ["test"], SimpleNamespace(), engine=2, known=lambda _: True)
    assert reports == [AdminOpened("ses_1", request)]


def test_ending_an_answer_closes_its_admin_card_once_its_sudo_has_gone() -> None:
    from thoth.conversations import AdminClosed
    from thoth.engine import Finished, Text
    from thoth.permissions import AdminOutcome

    answers, reports = [], []

    def answer(session, password, request_id):
        answers.append((session, password, request_id))
        return AdminOutcome.ANSWERED

    cards = InProcessCards(
        SimpleNamespace(),
        SimpleNamespace(),
        SimpleNamespace(answer=answer, sudo_waits=lambda _session: False),
        lambda _: None,
        reports.append,
    )
    cards.ended(Text("ses_1", "answer"))
    assert answers == []
    cards.ended(Finished("ses_1"))
    assert answers == [("ses_1", None, None)]
    assert reports == [AdminClosed("ses_1", False)]


def test_restoring_a_session_deleted_after_the_active_read_does_not_abort_connection():
    from osiris.platform import HttpError

    from thoth.conversations import RestoreWaiting

    heard = []

    def gone(_session):
        raise HttpError(404, "gone")

    RestoreWaiting(lambda: SimpleNamespace(waiting=gone), heard.append)("ses")
    assert heard == []


def test_a_failed_waiting_read_other_than_deletion_is_retried_by_connection():
    import pytest
    from osiris.platform import HttpError

    from thoth.conversations import RestoreWaiting

    def broken(_session):
        raise HttpError(500, "unavailable")

    with pytest.raises(HttpError, match="HTTP 500"):
        RestoreWaiting(lambda: SimpleNamespace(waiting=broken), lambda _: None)("ses")


def test_a_failed_approval_reply_checks_the_engines_pending_requests_immediately():
    asked = Asking("ses_1", "request_1", "read", ("notes",), "call_1")
    allowed = Allowed("ses_1", "read", ("notes",), "call_1")
    changes = []
    cards = InProcessCards(
        SimpleNamespace(answer=lambda *_: allowed, needs_restore=lambda _: True),
        SimpleNamespace(),
        SimpleNamespace(),
        lambda session: changes.append(("restored", session)),
        lambda change: changes.append(("reported", change)),
    )
    cards.answer_approval(asked, Answer.ONCE, "")
    assert changes == [("reported", allowed), ("restored", "ses_1")]

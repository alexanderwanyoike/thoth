"""The cards a held action and a form show under their answer, each the same
card every time it is drawn, so what is typed in it survives a redraw; the
answer reaches the Engine off the main loop."""

from collections.abc import Callable
from typing import Protocol

from gi.repository import Gtk

from thoth.conversations import Change, Conversation, Turn
from thoth.engine import FormAnswer, FormAsked
from thoth.permissions import Answer, Asking, Decision, PermissionJobs
from thoth.ui.approval_card import ApprovalCard
from thoth.ui.approval_presenter import approval_view
from thoth.ui.form_card import FormCard
from thoth.ui.subscriptions import Subscriptions


class PermissionHost(Protocol):
    """What the approval and form cards read of the application, each time."""

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    reports: Subscriptions[Change]

    def load_history(self) -> None: ...

    def conversation_of(self, session: str) -> Conversation | None: ...

    def refresh(self) -> object: ...


class PermissionCards:
    def __init__(self, jobs: PermissionJobs, host: PermissionHost) -> None:
        self._jobs = jobs
        self._host = host
        self._approvals: dict[tuple[str, str], ApprovalCard] = {}
        self._forms: dict[str, FormCard] = {}

    def approval_card(self, turn: Turn) -> Gtk.Widget:
        """The card for a held action."""
        asking, held = turn.asking, turn.held
        if asking is None or held is None:
            return Gtk.Box()
        key = (asking.session, asking.request)
        if key not in self._approvals:
            self._approvals[key] = ApprovalCard(
                approval_view(held),
                on_answer=lambda answer, reply: self.answer_card(asking, answer, reply),
            )
        return self._approvals[key]

    def answer_card(self, asking: Asking, answer: Answer, reply: str) -> None:
        """The Engine is answered off the main loop; the decision comes back
        to the Conversation like any other."""
        self._approvals.pop((asking.session, asking.request), None)
        approval = self._jobs.approval

        def answered(decision: Decision | None) -> None:
            if decision is not None:
                self._host.reports.deliver(decision)
            self._host.load_history()

        self._host.background(lambda: approval.answer(asking, answer, reply), answered)

    def form_card(self, turn: Turn) -> Gtk.Widget:
        """The card for what the model asks the person."""
        form = turn.form
        if form is None:
            return Gtk.Box()
        if form.form not in self._forms:
            self._forms[form.form] = FormCard(
                form, on_answer=lambda answers: self.answer_form(form, answers)
            )
        return self._forms[form.form]

    def answer_form(self, form: FormAsked, answers: dict[str, FormAnswer]) -> None:
        """The card goes at once and the Engine is answered off the main loop;
        an answer it refuses brings the same card back, as it was left."""
        conversation = self._host.conversation_of(form.session)
        if conversation is not None:
            conversation.form_answered()
            self._host.refresh()
        form_answer = self._jobs.form

        def sent(why: str | None) -> None:
            if why is None:
                self._forms.pop(form.form, None)
            elif conversation is not None:
                conversation.form_refused(form, why)
                self._host.refresh()
            self._host.load_history()

        self._host.background(lambda: form_answer.answer(form, answers), sent)

"""The cards a held action and a form show under their answer, each the same
card every time it is drawn, so what is typed in it survives a redraw; the
answer reaches the Engine off the main loop."""

from collections.abc import Callable
from typing import Protocol

from gi.repository import Gtk

from thoth.conversations import Turn
from thoth.engine import FormAnswer, FormAsked
from thoth.permissions import Answer, Asking
from thoth.ui.approval_card import ApprovalCard
from thoth.ui.approval_presenter import approval_view
from thoth.ui.form_card import FormCard
from thoth.way_in import CardAnswerConflict, CardsClient


class PermissionHost(Protocol):
    """What the approval and form cards read of the application, each time."""

    def background[T](
        self, work: Callable[[], T], done: Callable[[T], None]
    ) -> None: ...

    def load_history(self) -> None: ...

    def show_card_problem(self, session: str | None, message: str) -> None: ...


class PermissionCards:
    def __init__(self, client: CardsClient, host: PermissionHost) -> None:
        self._client = client
        self._host = host
        self._approvals: dict[tuple[str, str], ApprovalCard] = {}
        self._forms: dict[str, FormCard] = {}
        self._sending_forms: set[str] = set()

    def approval_card(self, turn: Turn) -> Gtk.Widget:
        """The card for a held action."""
        asking, held = turn.asking, turn.held
        if asking is None or held is None:
            return Gtk.Box()
        key = (asking.session, asking.request)
        if key not in self._approvals:
            self._approvals[key] = ApprovalCard(
                approval_view(held, always=asking.always),
                on_answer=lambda answer, reply: self.answer_card(asking, answer, reply),
            )
        return self._approvals[key]

    def answer_card(self, asking: Asking, answer: Answer, reply: str) -> None:
        """The Engine is answered off the main loop; the decision comes back
        to the Conversation like any other."""
        self._approvals.pop((asking.session, asking.request), None)

        def answered(result: CardAnswerConflict | None) -> None:
            if result is not None:
                self._host.show_card_problem(asking.session, result.message)
            self._host.load_history()

        self._host.background(
            lambda: self._client.answer_approval(asking, answer, reply),
            answered,
        )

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

        if form.form in self._sending_forms:
            return
        self._sending_forms.add(form.form)
        card = self._forms.get(form.form)
        if card is not None:
            card.problem.show_message(None)
            card.set_sensitive(False)

        def submit() -> str | CardAnswerConflict | Exception | None:
            try:
                return self._client.answer_form(form, answers)
            except Exception as error:
                return error

        def sent(why: str | CardAnswerConflict | Exception | None) -> None:
            self._sending_forms.discard(form.form)
            if isinstance(why, CardAnswerConflict):
                self._forms.pop(form.form, None)
                self._host.show_card_problem(form.session, why.message)
            elif why is None:
                self._forms.pop(form.form, None)
            elif card is not None:
                card.set_sensitive(True)
                if isinstance(why, Exception):
                    card.problem.show_message(str(why))
            self._host.load_history()

        self._host.background(submit, sent)

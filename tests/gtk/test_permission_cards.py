"""The card a held action waits on is the same one each time it is drawn, and
its answer reaches the Engine off the main loop."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from types import SimpleNamespace

from gi.repository import Gtk

from thoth.activity import Step
from thoth.conversations import Turn
from thoth.engine import Action
from thoth.permissions import Answer, Asking
from thoth.ui.permission_cards import PermissionCards

from .conftest import widgets
from .test_approval_card import button

ASKING = Asking("ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1")
HELD = Step(
    Action.COMMAND, ("ls /etc",), call="call_1", input={"command": "ls -la /etc"}
)


def cards() -> tuple[PermissionCards, SimpleNamespace]:
    """The cards over an approval job that records each answer; work runs at
    once, as if the main loop had it back."""
    seen = SimpleNamespace(answered=[], reloaded=0)

    def answer(asking: Asking, given: Answer, reply: str) -> None:
        seen.answered.append((asking, given, reply))

    def at_once(work: Callable[[], object], done: Callable[[object], None]) -> None:
        done(work())

    def reload() -> None:
        seen.reloaded += 1

    client = SimpleNamespace(answer_approval=answer)
    host = SimpleNamespace(
        background=at_once,
        load_history=reload,
        conversation_of=lambda _session: None,
        refresh=lambda: None,
    )
    return PermissionCards(client, host), seen


def held() -> Turn:
    return Turn("List /etc", asking=ASKING, held=HELD)


def test_a_held_action_has_the_same_card_each_time_it_is_drawn() -> None:
    permission_cards, _ = cards()
    turn = held()
    assert permission_cards.approval_card(turn) is permission_cards.approval_card(turn)


def test_answering_the_card_reaches_the_engine_and_the_decision_comes_back() -> None:
    permission_cards, seen = cards()
    card = permission_cards.approval_card(held())
    button(card, "Allow once").emit("clicked")
    assert seen.answered == [(ASKING, Answer.ONCE, "")]
    assert seen.reloaded == 1


def test_the_card_offers_always_allow_only_when_the_engine_takes_it() -> None:
    permission_cards, _ = cards()
    no_always = replace(ASKING, always=False)
    card = permission_cards.approval_card(
        Turn("List /etc", asking=no_always, held=HELD)
    )
    labels = [
        widget.get_label() for widget in widgets(card) if isinstance(widget, Gtk.Button)
    ]
    assert "Always allow here" not in labels
    assert "Allow once" in labels


def test_an_answered_card_is_made_again_when_the_action_is_held_again() -> None:
    permission_cards, _ = cards()
    turn = held()
    card = permission_cards.approval_card(turn)
    button(card, "Deny").emit("clicked")
    assert permission_cards.approval_card(turn) is not card


def test_nothing_held_draws_an_empty_card() -> None:
    permission_cards, _ = cards()
    card = permission_cards.approval_card(Turn("List /etc"))
    assert isinstance(card, Gtk.Box)
    assert card.get_first_child() is None


def test_no_form_asked_draws_an_empty_card() -> None:
    permission_cards, _ = cards()
    card = permission_cards.form_card(Turn("List /etc"))
    assert isinstance(card, Gtk.Box)
    assert card.get_first_child() is None


def test_a_form_submission_that_loses_its_socket_keeps_its_answers():
    from thoth.engine import FormAsked, FormField

    from .conftest import find, now

    form = FormAsked(
        "ses_1", "form", (FormField("name", "Name", "Which?", custom=True),)
    )

    def refused(*_):
        raise ConnectionError("Thoth is not reachable")

    client = SimpleNamespace(answer_form=refused)
    host = SimpleNamespace(background=now, load_history=lambda: None)
    permission_cards = PermissionCards(client, host)
    turn = Turn("Name", form=form)
    card = permission_cards.form_card(turn)
    entry = find(card, Gtk.Entry)
    entry.set_text("My answer")
    find(card, Gtk.Button, "Send").emit("clicked")
    assert card.get_sensitive()
    assert card.problem.get_text() == "Thoth is not reachable"
    assert entry.get_text() == "My answer"
    assert permission_cards.form_card(turn) is card
    assert not permission_cards._sending_forms


def test_a_form_answered_elsewhere_reports_the_conflict_after_it_closes():
    from thoth.engine import FormAsked, FormField
    from thoth.way_in import CardAnswerConflict

    messages = []
    waiting = []
    host = SimpleNamespace(
        background=lambda work, done: waiting.append((work, done)),
        load_history=lambda: None,
        show_card_problem=lambda session, message: messages.append((session, message)),
    )

    def answer(*_):
        return CardAnswerConflict("answered on another screen")

    cards = PermissionCards(SimpleNamespace(answer_form=answer), host)
    form = FormAsked("ses_1", "form", (FormField("name", "Name", "Name?"),))
    cards.answer_form(form, {"name": "Timer"})
    work, done = waiting.pop()
    done(work())
    assert messages == [("ses_1", "answered on another screen")]


def test_approval_answer_conflict_is_a_deliberate_screen_result():
    from thoth.way_in import CardAnswerConflict

    messages = []
    host = SimpleNamespace(
        background=lambda work, done: done(work()),
        load_history=lambda: None,
        show_card_problem=lambda session, message: messages.append((session, message)),
    )
    client = SimpleNamespace(
        answer_approval=lambda *_: CardAnswerConflict("answered on another screen")
    )
    PermissionCards(client, host).answer_card(ASKING, Answer.ONCE, "")
    assert messages == [("ses_1", "answered on another screen")]

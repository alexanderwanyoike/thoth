"""The card a held action waits on is the same one each time it is drawn, and
its answer reaches the Engine off the main loop."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace

from gi.repository import Gtk

from thoth.activity import Step
from thoth.conversations import Turn
from thoth.engine import Action
from thoth.permissions import Answer, Asking
from thoth.ui.permission_cards import PermissionCards

from .test_approval_card import button

ASKING = Asking("ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1")
HELD = Step(
    Action.COMMAND, ("ls /etc",), call="call_1", input={"command": "ls -la /etc"}
)


def cards() -> tuple[PermissionCards, SimpleNamespace]:
    """The cards over an approval job that records each answer; work runs at
    once, as if the main loop had it back."""
    seen = SimpleNamespace(answered=[], delivered=[], reloaded=0)

    def answer(asking: Asking, given: Answer, reply: str) -> str:
        seen.answered.append((asking, given, reply))
        return "decision"

    def at_once(work: Callable[[], object], done: Callable[[object], None]) -> None:
        done(work())

    def reload() -> None:
        seen.reloaded += 1

    jobs = SimpleNamespace(approval=SimpleNamespace(answer=answer))
    host = SimpleNamespace(
        background=at_once,
        reports=SimpleNamespace(deliver=seen.delivered.append),
        load_history=reload,
        conversation_of=lambda _session: None,
        refresh=lambda: None,
    )
    return PermissionCards(jobs, host), seen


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
    assert (seen.delivered, seen.reloaded) == (["decision"], 1)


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

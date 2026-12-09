"""A request still waiting when the drawer restarts gets its card back (#182)."""

from __future__ import annotations

from types import SimpleNamespace

from tests.test_harness import GPT
from thoth.engine import Action, Choice, FormAsked, FormField, PastTurn, ToolRequested

from .test_form_card import choice, send
from .test_side_by_side import app, asked


def test_a_request_still_waiting_comes_back_as_its_card() -> None:
    stand_in, _engine = app()
    conversation = asked(stand_in, "list /etc")
    session = stand_in.session or ""
    stand_in.requests = SimpleNamespace(
        waiting=lambda s: [ToolRequested(s, "per_1", Action.COMMAND, ("ls /etc",))]
    )
    stand_in.client.cards.restore_waiting(session)
    turn = conversation.turns[-1]
    assert turn.held is not None or turn.asking is not None


def test_a_form_still_open_comes_back_as_its_card_and_answers_the_engine() -> None:
    """The question tool's form outlives a restart of the drawer; without its
    card the answer hangs until stopped."""
    stand_in, engine = app()
    engine.past = [PastTurn("make it lavender at dusk", "", GPT)]
    mood = FormAsked(
        "ses_9",
        "frm_1",
        (FormField("q0", "Mood", "Which dusk?", (Choice("Deep dusk", "Deep dusk"),)),),
    )
    stand_in.requests = SimpleNamespace(waiting=lambda _session: [mood])
    stand_in.open_past("ses_9")
    stand_in.client.cards.restore_waiting("ses_9")
    turn = stand_in.conversation.turns[-1]
    assert turn.form == mood
    card = stand_in.permission_cards.form_card(turn)
    choice(card, "Deep dusk").set_active(True)
    send(card)
    assert engine.forms_answered == [("ses_9", "frm_1", {"q0": "Deep dusk"})]


def test_what_the_engine_still_waits_on_is_heard_through_the_use_case() -> None:
    """They are Engine events, so they reach the window's jobs the way every
    other event does."""
    stand_in, _engine = app()
    asked(stand_in, "list /etc")
    session = stand_in.session or ""
    request = ToolRequested(session, "per_1", Action.COMMAND, ("ls /etc",))
    stand_in.requests = SimpleNamespace(waiting=lambda _s: [request])
    heard: list[object] = []
    stand_in.hearing = SimpleNamespace(heard=heard.append)

    stand_in.client.cards.restore_waiting(session)

    assert heard == [request]


def test_opening_a_past_conversation_does_not_restore_its_cards_from_the_screen():
    from thoth.conversations import Conversation
    from thoth.ui.conversation_history import ConversationHistory

    talk = Conversation(session="ses_1")

    def unexpected(_session):
        raise AssertionError("The service restores cards before the Screen opens")

    host = SimpleNamespace(
        session=None,
        leave=lambda: True,
        window=lambda: SimpleNamespace(clear=lambda: None, refresh=lambda: None),
        background=lambda work, done: done(work()),
        load_history=lambda: None,
        update_canvas=lambda: None,
        restore_waiting=unexpected,
    )
    client = SimpleNamespace(conversation=lambda _: talk, open_past=lambda _: talk)
    ConversationHistory(host, client).open_past("ses_1")
    assert host.conversation is talk

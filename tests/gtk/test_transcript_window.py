"""Tests for windowed Transcript rendering, LRU session caching, and rapid-switch guards."""

from __future__ import annotations

from types import SimpleNamespace

from gi.repository import Gtk

from thoth.conversations import Conversation, State, Turn
from thoth.markdown import InlineStyle
from thoth.ui.conversation_history import ConversationHistory
from thoth.ui.transcript import INITIAL_WINDOW, WINDOW_STEP, Transcript
from thoth.ui.turn_cards import TurnCards
from thoth.ui.turn_view import TurnView

from .conftest import texts

STYLE = InlineStyle(code_foreground="#ffffff", code_background="#000000")


def _turns(count: int, prefix: str = "q") -> list[Turn]:
    return [Turn(f"{prefix}-{i}", f"Answer {i}", State.DONE) for i in range(count)]


def _make_turn(turn: Turn) -> TurnView:
    return TurnView(turn, TurnCards(program=Gtk.Label))


def test_long_transcript_draws_only_newest_window_and_loads_earlier_on_demand() -> None:
    turns = _turns(40)
    transcript = Transcript(turns=lambda: turns, readable=820)

    transcript.draw(turns, _make_turn, STYLE, None, restyle=False)

    assert len(transcript.views) == INITIAL_WINDOW
    assert transcript._window_start == 40 - INITIAL_WINDOW

    transcript.load_earlier()
    assert len(transcript.views) == INITIAL_WINDOW + WINDOW_STEP
    assert transcript._window_start == 40 - INITIAL_WINDOW - WINDOW_STEP

    transcript.jump(0)
    assert transcript._window_start == 0
    assert len(transcript.views) == 40


def test_switching_sessions_parks_and_restores_video_free_views() -> None:
    turns_a = _turns(20, "a")
    turns_b = _turns(20, "b")
    current = turns_a
    transcript = Transcript(turns=lambda: current, readable=820)

    transcript.switch_session("ses_a", turns_a)
    transcript.draw(turns_a, _make_turn, STYLE, None, restyle=False)
    views_a = list(transcript.views)

    current = turns_b
    transcript.switch_session("ses_b", turns_b)
    transcript.draw(turns_b, _make_turn, STYLE, None, restyle=False)
    assert transcript.views != views_a

    current = turns_a
    transcript.switch_session("ses_a", turns_a)
    assert transcript.views == views_a


def test_rapid_switch_ignores_stale_open_past_result() -> None:
    pending: list[tuple[object, object]] = []
    talk_a = Conversation(session="ses_a")
    talk_b = Conversation(session="ses_b")
    host = SimpleNamespace(
        conversation=Conversation(),
        session=None,
        leave=lambda: True,
        window=lambda: SimpleNamespace(refresh=lambda: None),
        background=lambda work, done: pending.append((work, done)),
        load_history=lambda: None,
        update_canvas=lambda: None,
    )
    talks = {"ses_a": talk_a, "ses_b": talk_b}
    client = SimpleNamespace(
        conversation=lambda _s: None,
        open_past=lambda s: talks[s],
    )
    history = ConversationHistory(host, client)

    history.open_past("ses_a")
    history.open_past("ses_b")

    work_b, done_b = pending[1]
    done_b(work_b())
    assert host.conversation is talk_b

    work_a, done_a = pending[0]
    done_a(work_a())
    assert host.conversation is talk_b


def test_a_restored_transcript_shows_answers_changed_while_it_was_parked() -> None:
    turns_a = _turns(20, "a")
    turns_b = _turns(20, "b")
    transcript = Transcript(turns=lambda: turns_a, readable=820)
    transcript.switch_session("ses_a", turns_a)
    transcript.draw(turns_a, _make_turn, STYLE, None, restyle=False)
    transcript.switch_session("ses_b", turns_b)
    transcript.draw(turns_b, _make_turn, STYLE, None, restyle=False)

    # Opened again from history: new turns with the same questions, one of
    # them answered differently since it was drawn.
    reopened = _turns(20, "a")
    reopened[10] = Turn("a-10", "Changed answer", State.DONE)
    transcript.switch_session("ses_a", reopened)
    transcript.draw(reopened, _make_turn, STYLE, None, restyle=False)

    shown = transcript.views[10 - transcript._window_start]
    assert "Changed answer" in texts(shown)

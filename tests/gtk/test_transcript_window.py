"""Tests for windowed Transcript rendering, LRU session caching, and rapid-switch guards."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from gi.repository import Gtk

from thoth.activity import Step
from thoth.conversations import Conversation, State, Turn
from thoth.engine import Attachment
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


_CLIP = Attachment("clip", "video/mp4", "clip.mp4", Path("/no/such/clip.mp4"), 0)


@pytest.mark.parametrize(
    "with_video",
    [
        Turn("a-0", "Here it is: ![clip](clip.mp4)", State.DONE),
        Turn("a-0", "Here it is.", State.DONE, shown=(_CLIP,)),
        Turn(
            "a-0",
            "Here it is.",
            State.DONE,
            steps=[Step("record", ("clip.mp4",), pictures=(_CLIP,))],
        ),
    ],
    ids=["answer", "shown", "step"],
)
def test_a_video_anywhere_in_a_turn_keeps_its_transcript_from_being_parked(
    with_video: Turn,
) -> None:
    turns_a = [with_video, *_turns(3, "a")]
    turns_b = _turns(3, "b")
    transcript = Transcript(turns=lambda: turns_a, readable=820)
    transcript.switch_session("ses_a", turns_a)
    transcript.draw(turns_a, _make_turn, STYLE, None, restyle=False)
    drawn = list(transcript.views)
    transcript.switch_session("ses_b", turns_b)
    transcript.draw(turns_b, _make_turn, STYLE, None, restyle=False)

    transcript.switch_session("ses_a", turns_a)

    # A video goes with its turn's view (thoth/ui/videos.py), so none of the
    # views that held it may be kept to be put back.
    assert not any(view in drawn for view in transcript.views)


def test_the_rail_lights_no_question_that_is_not_drawn_yet() -> None:
    from .test_composer_picker import settle
    from .test_rail import marks

    turns = _turns(40)
    transcript = Transcript(turns=lambda: turns, readable=820)
    transcript.draw(turns, _make_turn, STYLE, None, restyle=False)
    window = Gtk.Window(child=transcript, default_width=900, default_height=400)
    window.present()
    settle()
    transcript.update_rail()

    # At the top, only the button that shows earlier questions is above the
    # first drawn question: no earlier question is on screen.
    start = transcript._window_start
    lit = [m.has_css_class("lit") for m in marks(transcript.rail)]
    current = [m.has_css_class("current") for m in marks(transcript.rail)]
    assert start > 0
    assert transcript.scroller.get_vadjustment().get_value() == 0
    assert not any(lit[:start])
    assert current.index(True) == start
    window.destroy()

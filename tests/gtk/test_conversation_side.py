"""The panel beside the Conversation is filled only once the window is
drawn, and follows the Canvas while it is on screen."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from thoth.conversations import Conversation
from thoth.ui.conversation_side import ConversationSide


def host(drawer: object | None) -> SimpleNamespace:
    """The application as the side reads it; work off the main loop is
    dropped, and ``panels`` counts what asked for the panel."""
    side = SimpleNamespace(
        drawer=drawer,
        conversation=Conversation(),
        session=None,
        client=SimpleNamespace(workspace=SimpleNamespace(canvas=lambda *_: [])),
        refresh_offers=lambda: None,
        background=lambda _work, _done: None,
        panels=0,
    )

    def update_panel() -> None:
        side.panels += 1

    side.update_panel = update_panel
    return side


def test_no_window_yet_has_no_panel_to_fill() -> None:
    side, gathered = host(None), []
    side.background = lambda work, _done: gathered.append(work)
    ConversationSide(side).update_panel()
    assert gathered == []


def test_the_panel_on_screen_follows_the_canvas() -> None:
    panel = SimpleNamespace(get_mapped=lambda: True)
    side = host(SimpleNamespace(conversation_panel=panel))
    ConversationSide(side).update_canvas()
    assert side.panels == 1


def test_a_late_canvas_read_cannot_replace_another_project_draft() -> None:
    shown, pending = [], []
    side = host(
        SimpleNamespace(
            conversation_panel=SimpleNamespace(get_mapped=lambda: False),
            show_canvas=lambda files, _: shown.append(files),
        )
    )
    side.conversation.folder = Path("/work/first")
    side.background = lambda _, done: pending.append(done)
    ConversationSide(side).update_canvas()
    side.conversation.folder = Path("/work/second")
    pending.pop()([])
    assert shown == []

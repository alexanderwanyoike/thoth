"""Pictures Thoth's own tools make show under the answer (card 8 of "Images
and videos in Conversations")."""

from __future__ import annotations

from pathlib import Path

from gi.repository import Gtk

from thoth.activity import Step
from thoth.conversations import State, Turn
from thoth.log import Change

from .conftest import widgets
from .test_question_pictures import picture
from .test_turn_view import drawn


def made(path: Path) -> Turn:
    turn = Turn("paint me a misty forest", "Made Misty Forest.", State.DONE)
    turn.changes = [
        Change("Made Misty Forest", {"action": "delete_theme"}, picture=str(path)),
        Change("Applied Misty Forest", {"action": "apply_theme"}),
    ]
    return turn


def test_a_picture_a_tool_made_shows_under_the_answer(tmp_path: Path) -> None:
    forest = picture(tmp_path, "misty-forest.png", 1920, 1080)

    view = drawn(made(forest.path))

    shown = [w for w in widgets(view.made) if isinstance(w, Gtk.Picture)]
    assert len(shown) == 1
    paintable = shown[0].get_paintable()
    assert paintable.get_intrinsic_width() == 320
    assert view.made.get_halign() == Gtk.Align.START
    children = []
    child = view.get_first_child()
    while child is not None:
        children.append(child)
        child = child.get_next_sibling()
    assert children.index(view.made) == children.index(view.answer) + 1


def test_a_click_opens_a_made_picture_in_the_viewer(tmp_path: Path) -> None:
    forest = picture(tmp_path, "misty-forest.png", 1920, 1080)
    view = drawn(made(forest.path))

    view.made.get_first_child().emit("clicked")

    assert view.made.viewer is not None
    assert view.made.viewer.get_title() == "misty-forest.png"
    view.made.viewer.close()


def test_a_turn_with_no_made_pictures_shows_none() -> None:
    turn = Turn("hello", "Hi.", State.DONE)
    turn.changes = [Change("Applied Nord", None)]

    view = drawn(turn)

    assert not view.made.get_visible()


def test_a_picture_another_tool_gave_back_shows_under_the_answer(
    tmp_path: Path,
) -> None:
    """Card 9: the person sees what the model saw, such as a PNG it read."""
    shot = picture(tmp_path, "shot.png", 800, 600)
    turn = Turn("what is in shot.png?", "A clock.", State.DONE)
    turn.steps = [Step("read", ("shot.png",), call="call_1", pictures=(shot,))]

    view = drawn(turn)

    shown = [w for w in widgets(view.made) if isinstance(w, Gtk.Picture)]
    assert len(shown) == 1
    assert view.made.get_visible()


def test_a_made_picture_is_drawn_as_a_picture_whatever_its_name_ends_with(
    tmp_path: Path,
) -> None:
    """Review of #199: the window guessed the kind from the name, so a path
    ending in .mp4 became a video player. The picture tools write PNG."""
    forest = picture(tmp_path, "forest.png", 640, 480)
    odd = tmp_path / "forest.mp4"
    forest.path.rename(odd)

    view = drawn(made(odd))

    assert [w for w in widgets(view.made) if isinstance(w, Gtk.Video)] == []
    assert len([w for w in widgets(view.made) if isinstance(w, Gtk.Picture)]) == 1


def test_a_connectors_picture_shows_under_the_answer(tmp_path: Path) -> None:
    """Review of #200: a connector's picture comes back on a call with no
    step, and is kept on the turn."""
    shot = picture(tmp_path, "map.png", 800, 600)
    turn = Turn("show me the map", "Here it is.", State.DONE)
    turn.shown = (shot,)

    view = drawn(turn)

    assert len([w for w in widgets(view.made) if isinstance(w, Gtk.Picture)]) == 1

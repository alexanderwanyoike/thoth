"""The pictures a question was sent with, drawn above it (card 5 of
"Images and videos in Conversations")."""

from __future__ import annotations

from pathlib import Path

import pytest
from gi.repository import Gdk, GdkPixbuf, Gtk

from thoth.conversations import State, Turn
from thoth.engine import Attachment

from .conftest import texts, widgets
from .test_turn_view import drawn


def picture(folder: Path, name: str, width: int = 800, height: int = 600) -> Attachment:
    path = folder / name
    GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, width, height).savev(
        str(path), "png", [], []
    )
    return Attachment(f"id-{name}", "image/png", name, path, path.stat().st_size)


def asked(*attachments: Attachment, question: str = "what is this?") -> Turn:
    turn = Turn(question, "", State.DONE)
    turn.attachments = attachments
    return turn


def pictures(view) -> list[Gtk.Picture]:
    return [w for w in widgets(view) if isinstance(w, Gtk.Picture)]


def test_a_question_with_a_picture_draws_it_above_its_text(tmp_path: Path) -> None:
    view = drawn(asked(picture(tmp_path, "shot.png")))

    shown = pictures(view)
    assert len(shown) == 1
    order = list(widgets(view))
    question = next(
        w for w in order if isinstance(w, Gtk.Label) and w.get_text() == "what is this?"
    )
    assert order.index(shown[0]) < order.index(question)


def test_a_picture_in_a_question_is_at_most_240_by_160(tmp_path: Path) -> None:
    view = drawn(asked(picture(tmp_path, "wide.png", 3000, 1000)))

    shown = pictures(view)[0]
    width = shown.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
    height = shown.measure(Gtk.Orientation.VERTICAL, -1)[1]
    assert width <= 240
    assert height <= 160
    assert (width, height) == (240, 80)


def test_a_picture_no_longer_kept_draws_a_tile_that_says_so(tmp_path: Path) -> None:
    gone = Attachment("a1", "image/png", "shot.png", tmp_path / "gone", 4)

    view = drawn(asked(gone))

    assert pictures(view) == []
    assert "shot.png" in texts(view)
    assert "No longer kept" in texts(view)


def test_a_question_of_pictures_alone_draws_no_empty_bubble(tmp_path: Path) -> None:
    view = drawn(asked(picture(tmp_path, "shot.png"), question=""))

    bubbles = [
        w
        for w in widgets(view)
        if w.has_css_class("harness-question") and w.get_visible()
    ]
    assert bubbles == []


def test_pictures_that_arrive_after_the_question_are_drawn(tmp_path: Path) -> None:
    from .test_turn_view import STYLE

    turn = asked()
    view = drawn(turn)
    turn.attachments = (picture(tmp_path, "shot.png"),)

    view.update(turn, STYLE, None)

    assert len(pictures(view)) == 1


def test_a_click_on_a_picture_opens_it_whole_and_escape_closes_it(
    tmp_path: Path,
) -> None:
    view = drawn(asked(picture(tmp_path, "shot.png")))
    window = Gtk.Window(child=view)
    window.present()
    opener = next(
        w
        for w in widgets(view)
        if isinstance(w, Gtk.Button) and w.has_css_class("harness-question-picture")
    )

    opener.emit("clicked")

    viewer = view.pictures.viewer
    assert viewer is not None and viewer.get_visible()
    assert viewer.get_title() == "shot.png"
    viewer.close_on_key(Gdk.KEY_Escape)
    assert not viewer.get_visible()


def test_a_picture_whose_file_is_now_a_link_is_not_drawn(tmp_path: Path) -> None:
    """#188's Tech Debt: a kept copy is a regular file; a link in its place
    is not followed."""
    elsewhere = picture(tmp_path, "elsewhere.png")
    link = tmp_path / "a1"
    link.symlink_to(elsewhere.path)

    view = drawn(asked(Attachment("a1", "image/png", "shot.png", link, 4)))

    assert pictures(view) == []
    assert "No longer kept" in texts(view)


def test_a_file_that_is_not_a_picture_draws_a_tile(tmp_path: Path) -> None:
    notes = tmp_path / "notes.png"
    notes.write_text("not a picture")

    view = drawn(asked(Attachment("a1", "image/png", "notes.png", notes, 13)))

    assert pictures(view) == []
    assert "notes.png" in texts(view)


def test_drawing_the_same_pictures_again_changes_nothing(tmp_path: Path) -> None:
    from .test_turn_view import STYLE

    turn = asked(picture(tmp_path, "shot.png"))
    view = drawn(turn)
    before = pictures(view)

    view.update(turn, STYLE, None)

    assert pictures(view) == before


def test_other_keys_leave_the_picture_open(tmp_path: Path) -> None:
    from thoth.ui.picture_viewer import PictureViewer

    whole = Gdk.Texture.new_from_filename(str(picture(tmp_path, "shot.png").path))
    viewer = PictureViewer(whole, "shot.png", None)
    viewer.present()

    assert not viewer.close_on_key(Gdk.KEY_a)
    assert viewer.get_visible()
    viewer.close()


def _within(seconds: int):
    """Fail, not hang, when a read blocks. A timeout raised inside a GTK
    handler is only printed, so the returned check says whether it fired."""
    import signal

    fired = []

    def late(_signal, _frame):
        fired.append(True)
        raise TimeoutError("blocked")

    signal.signal(signal.SIGALRM, late)
    signal.alarm(seconds)

    def done() -> bool:
        signal.alarm(0)
        return not fired

    return done


def test_a_pipe_at_a_kept_path_draws_a_tile_without_blocking(tmp_path: Path) -> None:
    """Review of #193: a read of a pipe never returns, and the window hung each
    time the Conversation was drawn."""
    import os

    pipe = tmp_path / "a1"
    os.mkfifo(pipe)
    done = _within(5)

    view = drawn(asked(Attachment("a1", "image/png", "shot.png", pipe, 4)))

    assert done()
    assert pictures(view) == []
    assert "No longer kept" in texts(view)


def test_a_picture_that_became_a_pipe_does_not_open_or_block(tmp_path: Path) -> None:
    import os

    shot = picture(tmp_path, "shot.png")
    view = drawn(asked(shot))
    shot.path.unlink()
    os.mkfifo(shot.path)
    done = _within(5)

    view.pictures.get_first_child().emit("clicked")

    assert done()
    assert view.pictures.viewer is None


def test_a_question_of_pictures_alone_has_no_pencil(tmp_path: Path) -> None:
    """Review of #193: the pencil stood alone, and editing gave the composer
    the question's words, which are none, losing the pictures."""
    from thoth.ui.go_back_choices import GoBackChoices
    from thoth.ui.turn_cards import TurnCards
    from thoth.ui.turn_view import TurnView

    from .test_turn_view import STYLE, icon_button

    turn = asked(picture(tmp_path, "shot.png"), question="")
    turn.message = "msg_1"
    view = TurnView(
        turn,
        TurnCards(program=lambda _n: Gtk.Label()),
        GoBackChoices(
            edit=lambda _t: None, try_again=lambda _t: None, may_go_back=lambda _t: True
        ),
    )
    view.update(turn, STYLE, None)

    assert not icon_button(view, "document-edit-symbolic").get_visible()


def test_the_viewer_does_not_enlarge_a_small_picture(tmp_path: Path) -> None:
    """Review of #193: a 40 by 30 picture filled most of the screen, blurred."""
    from thoth.ui.picture_viewer import PictureViewer

    small = picture(tmp_path, "small.png", 40, 30)
    whole = Gdk.Texture.new_from_filename(str(small.path))

    viewer = PictureViewer(whole, "small.png", None)

    assert viewer.get_default_size() == (40, 30)
    assert viewer.get_child().get_content_fit() == Gtk.ContentFit.SCALE_DOWN
    viewer.close()


@pytest.mark.parametrize(("width", "height"), ((295, 100), (3001, 100)))
def test_a_picture_is_never_a_pixel_over_its_largest(
    tmp_path: Path, width: int, height: int
) -> None:
    """Review of #193: rounding up a scaled width gave 241 for these."""
    view = drawn(asked(picture(tmp_path, "wide.png", width, height)))

    (drawn_picture,) = pictures(view)
    paintable = drawn_picture.get_paintable()
    assert paintable.get_intrinsic_width() <= 240
    assert paintable.get_intrinsic_height() <= 160


def test_a_closed_viewer_lets_its_picture_go(tmp_path: Path) -> None:
    """Review of #193: each turn held its last viewer and its full size
    picture until another was opened."""
    view = drawn(asked(picture(tmp_path, "shot.png")))
    view.pictures.get_first_child().emit("clicked")
    viewer = view.pictures.viewer

    viewer.close()

    assert view.pictures.viewer is None


def test_the_viewer_closes_with_its_window(tmp_path: Path) -> None:
    from thoth.ui.picture_viewer import PictureViewer

    whole = Gdk.Texture.new_from_filename(str(picture(tmp_path, "shot.png").path))

    viewer = PictureViewer(whole, "shot.png", Gtk.Window())

    assert viewer.get_destroy_with_parent()


def test_escape_through_the_key_controller_closes_the_viewer(tmp_path: Path) -> None:
    """Review of #193: the tests called close_on_key, not the controller."""
    from thoth.ui.picture_viewer import PictureViewer

    whole = Gdk.Texture.new_from_filename(str(picture(tmp_path, "shot.png").path))
    viewer = PictureViewer(whole, "shot.png", None)
    viewer.present()
    keys = next(
        each
        for each in viewer.observe_controllers()
        if isinstance(each, Gtk.EventControllerKey)
    )

    keys.emit("key-pressed", Gdk.KEY_Escape, 9, Gdk.ModifierType(0))

    assert not viewer.get_visible()


def test_a_picture_over_the_limit_is_not_read(tmp_path: Path, monkeypatch) -> None:
    from thoth.ui import kept_bytes

    monkeypatch.setattr(kept_bytes, "LIMIT", 10)
    shot = picture(tmp_path, "shot.png")

    assert kept_bytes.kept_bytes(shot.path) is None


def test_a_file_that_is_not_a_picture_does_not_open(tmp_path: Path) -> None:
    shot = picture(tmp_path, "shot.png")
    view = drawn(asked(shot))
    shot.path.write_text("not a picture any more")

    view.pictures.get_first_child().emit("clicked")

    assert view.pictures.viewer is None


def test_a_viewer_destroyed_with_its_window_lets_its_picture_go(
    tmp_path: Path,
) -> None:
    """Review round 2 of #193: destroy emits no close-request, so the box kept
    the destroyed viewer and its picture."""
    view = drawn(asked(picture(tmp_path, "shot.png")))
    view.pictures.get_first_child().emit("clicked")

    view.pictures.viewer.destroy()

    assert view.pictures.viewer is None


def test_large_image_decodes_asynchronously_and_hits_thumbnail_cache(
    tmp_path: Path,
) -> None:
    import io
    import time

    from gi.repository import GLib
    from PIL import Image

    from thoth.background import off_main_loop
    from thoth.ui.question_pictures import _THUMB_CACHE, QuestionPictures
    from thoth.ui.videos import Videos

    img = Image.effect_noise((640, 480), 40).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    path = tmp_path / "large.png"
    path.write_bytes(buf.getvalue())
    att = Attachment("a1", "image/png", "large.png", path, path.stat().st_size)
    assert att.size >= 64 * 1024

    _THUMB_CACHE.clear()
    box = QuestionPictures(
        Videos(),
        background=lambda work, done: off_main_loop(work, done, lambda _e: None),
    )
    box.draw((att,))
    ctx = GLib.MainContext.default()
    deadline = time.monotonic() + 5.0
    while len(_THUMB_CACHE) < 1 and time.monotonic() < deadline:
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(0.01)
    assert len(_THUMB_CACHE) == 1
    first = box.get_first_child()
    assert first is not None and first.get_first_child() is not None

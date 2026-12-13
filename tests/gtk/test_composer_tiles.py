"""Pictures and videos in the composer before the question goes: a tile for
each, a way to remove one, and Send with no text (HLDD option A)."""

from __future__ import annotations

from pathlib import Path

from gi.repository import GdkPixbuf, Gtk

from .conftest import texts, widgets
from .test_drawer import drawer


def png(folder: Path, name: str = "shot.png") -> Path:
    path = folder / name
    GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 4, 4).savev(
        str(path), "png", [], []
    )
    return path


def tiles(window) -> list[str]:
    return [tile.get_tooltip_text() for tile in window.composer.tiles.shown()]


def test_an_added_picture_shows_as_a_tile_with_its_name(tmp_path: Path) -> None:
    window, _ = drawer()

    window.composer.attachments.add(png(tmp_path), "shot.png")

    assert tiles(window) == ["shot.png"]
    assert any(isinstance(w, Gtk.Picture) for w in widgets(window.composer.tiles))


def test_send_with_only_a_picture_sends_it_and_empties_the_tiles(
    tmp_path: Path,
) -> None:
    window, _ = drawer()
    window.composer.attachments.add(png(tmp_path), "shot.png")

    window.composer.send.emit("clicked")

    assert window.app.asked == [""]
    assert [each.name for each in window.app.attached[0]] == ["shot.png"]
    assert tiles(window) == []


def test_the_remove_button_removes_its_tile(tmp_path: Path) -> None:
    window, _ = drawer()
    window.composer.attachments.add(png(tmp_path, "one.png"), "one.png")
    window.composer.attachments.add(png(tmp_path, "two.png"), "two.png")

    window.composer.tiles.shown()[0].remove_button.emit("clicked")

    assert tiles(window) == ["two.png"]


def test_a_file_that_cannot_be_attached_says_why_in_the_composer(
    tmp_path: Path,
) -> None:
    window, _ = drawer()
    notes = tmp_path / "notes.txt"
    notes.write_text("hi")

    window.composer.attachments.add(notes, "notes.txt")

    assert "notes.txt: Attach an image or a video" in texts(window.composer)
    assert tiles(window) == []


def test_send_with_neither_text_nor_a_picture_sends_nothing() -> None:
    window, _ = drawer()

    window.composer.send.emit("clicked")

    assert window.app.asked == []


def test_a_video_shows_as_a_tile_with_a_video_mark(tmp_path: Path) -> None:
    window, _ = drawer()
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"mp4")

    window.composer.attachments.add(clip, "clip.mp4")

    assert tiles(window) == ["clip.mp4"]
    marks = [w for w in widgets(window.composer.tiles) if isinstance(w, Gtk.Image)]
    assert any(m.get_icon_name() == "video-x-generic-symbolic" for m in marks)


def test_the_application_keeps_an_attachment_through_the_service() -> None:
    from types import SimpleNamespace

    from thoth.ui.app import Application

    asked: list[tuple[Path, str]] = []

    def keep(source: Path, name: str) -> str:
        asked.append((source, name))
        return "kept"

    host = SimpleNamespace(
        client=SimpleNamespace(attachments=SimpleNamespace(keep=keep))
    )

    assert (
        Application.keep_attachment(host, Path("/home/tester/shot.png"), "shot.png")
        == "kept"
    )
    assert asked == [(Path("/home/tester/shot.png"), "shot.png")]


def test_a_tile_stays_its_size_whatever_the_size_of_its_picture(
    tmp_path: Path,
) -> None:
    """Seen by hand: a wallpaper made a tile as tall as the drawer."""
    from thoth.engine import Attachment
    from thoth.ui.attachment_tile import SIDE, AttachmentTile

    wide = tmp_path / "wide.png"
    GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1200, 700).savev(
        str(wide), "png", [], []
    )
    tile = AttachmentTile(Attachment("a1", "image/png", "wide.png", wide, 9))

    for orientation in (Gtk.Orientation.HORIZONTAL, Gtk.Orientation.VERTICAL):
        _minimum, natural, _, _ = tile.measure(orientation, -1)
        assert natural == SIDE


def test_a_picture_that_cannot_be_read_shows_a_picture_mark(tmp_path: Path) -> None:
    window, _ = drawer()
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not a png")

    window.composer.attachments.add(broken, "broken.png")

    assert tiles(window) == ["broken.png"]
    marks = [w for w in widgets(window.composer.tiles) if isinstance(w, Gtk.Image)]
    assert any(m.get_icon_name() == "image-x-generic-symbolic" for m in marks)


def test_the_drawer_draws_again_after_a_question_of_pictures_alone(
    tmp_path: Path,
) -> None:
    window, _ = drawer()
    window.composer.attachments.add(png(tmp_path), "shot.png")
    window.composer.send.emit("clicked")

    window.refresh()

    assert window.app.attached


def test_send_waits_while_a_picture_is_still_being_kept(tmp_path: Path) -> None:
    from .test_composer_attachments import Later

    window, _ = drawer()
    later = Later()
    window.composer.attachments._background = later
    window.composer.attachments.add(png(tmp_path), "shot.png")
    window.entry.get_buffer().set_text("what is this?")

    window.composer.send.emit("clicked")

    assert window.app.asked == []
    assert "what is this?" in typed(window)
    assert "shot.png" in [t.get_tooltip_text() for t in window.composer.tiles.waiting()]
    later.finish(0)
    window.composer.send.emit("clicked")
    assert [each.name for each in window.app.attached[0]] == ["shot.png"]


def typed(window) -> str:
    buffer = window.entry.get_buffer()
    return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)


def test_pictures_wait_in_the_composer_while_osiris_works(tmp_path: Path) -> None:
    window, _ = drawer()
    window.app.conversation.asked("count to sixty")
    window.refresh()
    window.composer.attachments.add(png(tmp_path), "shot.png")
    window.entry.get_buffer().set_text("and this?")

    window.composer._cut_in(None)

    assert window.app.sent_now == []
    assert tiles(window) == ["shot.png"]
    assert "Send pictures and videos once Osiris has answered" in texts(window.composer)


def test_a_thin_picture_is_not_scaled_up_whole_for_its_tile(
    tmp_path: Path, monkeypatch
) -> None:
    """Review of #191: a 1 x 20000 picture was scaled to 64 x 1280000 before
    the crop, which took seconds and hundreds of megabytes."""
    from thoth.engine import Attachment
    from thoth.ui.attachment_tile import SIDE, AttachmentTile

    thin = tmp_path / "thin.png"
    GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1, 3000).savev(
        str(thin), "png", [], []
    )
    asked: list[tuple[int, int]] = []
    load = GdkPixbuf.Pixbuf.new_from_file_at_scale

    def spy(path, width, height, keep):
        asked.append((width, height))
        return load(path, width, height, keep)

    monkeypatch.setattr(GdkPixbuf.Pixbuf, "new_from_file_at_scale", spy)

    tile = AttachmentTile(Attachment("a1", "image/png", "thin.png", thin, 9))

    assert all(width * height <= 3000 for width, height in asked)
    assert tile.measure(Gtk.Orientation.VERTICAL, -1)[1] == SIDE


def test_drawing_the_tiles_again_reads_no_picture_again(
    tmp_path: Path, monkeypatch
) -> None:
    """Review of #191: every change decoded every picture again on the
    window thread."""
    from thoth.ui import attachment_tile

    read: list[Path] = []
    thumbnail = attachment_tile._thumbnail

    def counted(path: Path):
        read.append(path)
        return thumbnail(path)

    monkeypatch.setattr(attachment_tile, "_thumbnail", counted)
    window, _ = drawer()

    window.composer.attachments.add(png(tmp_path, "one.png"), "one.png")
    window.composer.attachments.add(png(tmp_path, "two.png"), "two.png")

    assert len(read) == 2


def test_a_file_still_being_kept_keeps_its_place_among_the_tiles(
    tmp_path: Path,
) -> None:
    from .test_composer_attachments import Later

    window, _ = drawer()
    later = Later()
    window.composer.attachments._background = later
    window.composer.attachments.add(png(tmp_path, "one.png"), "one.png")
    window.composer.attachments.add(png(tmp_path, "two.png"), "two.png")

    later.finish(1)

    row = window.composer.tiles.shown()[0].get_parent()
    names = []
    child = row.get_first_child()
    while child is not None:
        names.append(child.get_tooltip_text())
        child = child.get_next_sibling()
    assert names == ["one.png", "two.png"]


def test_the_busy_word_goes_when_the_drawer_shows_osiris_has_answered(
    tmp_path: Path,
) -> None:
    window, _ = drawer()
    turn = window.app.conversation.asked("count to sixty")
    window.refresh()
    window.composer.attachments.add(png(tmp_path), "shot.png")
    window.composer._cut_in(None)
    assert "Send pictures and videos once Osiris has answered" in texts(window.composer)
    from thoth.conversations import State

    turn.move(State.DONE)
    window.refresh()

    assert "Send pictures and videos once Osiris has answered" not in texts(
        window.composer
    )

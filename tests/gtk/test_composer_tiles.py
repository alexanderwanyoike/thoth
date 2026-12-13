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

    window.composer.tiles.shown()[0].remove.emit("clicked")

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

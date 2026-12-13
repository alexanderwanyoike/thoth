"""How pictures and videos reach the composer: pasted, dropped or chosen
with the attach button (HLDD option A)."""

from __future__ import annotations

import time
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, Gio, GLib

from .test_composer_tiles import png, tiles
from .test_drawer import drawer


def until(done) -> None:
    deadline = time.monotonic() + 5
    while not done() and time.monotonic() < deadline:
        GLib.MainContext.default().iteration(False)


def typed(window) -> str:
    buffer = window.entry.get_buffer()
    return buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)


def test_a_pasted_picture_shows_as_a_tile_and_pastes_no_text() -> None:
    window, _ = drawer()
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 4, 4)
    texture = Gdk.Texture.new_for_pixbuf(pixbuf)
    window.entry.get_clipboard().set_content(Gdk.ContentProvider.new_for_value(texture))

    window.entry.emit("paste-clipboard")
    until(lambda: tiles(window))

    assert tiles(window) == ["Pasted picture.png"]
    assert typed(window) == ""


def test_pasted_text_still_pastes() -> None:
    window, _ = drawer()
    window.entry.get_clipboard().set("hello")

    window.entry.emit("paste-clipboard")
    until(lambda: typed(window))

    assert typed(window) == "hello"
    assert tiles(window) == []


def test_dropped_files_show_as_tiles(tmp_path: Path) -> None:
    window, _ = drawer()
    files = [Gio.File.new_for_path(str(png(tmp_path, n))) for n in ("a.png", "b.png")]

    window.composer.intake.dropped(None, Gdk.FileList.new_from_array(files), 0, 0)

    assert tiles(window) == ["a.png", "b.png"]


def test_files_chosen_with_the_attach_button_show_as_tiles(tmp_path: Path) -> None:
    window, _ = drawer()
    assert window.composer.attach.get_tooltip_text() == "Attach pictures or videos"

    window.composer.intake.chosen([Gio.File.new_for_path(str(png(tmp_path)))])

    assert tiles(window) == ["shot.png"]


def test_a_screenshot_offered_as_png_bytes_shows_as_a_tile(tmp_path: Path) -> None:
    """A screenshot tool offers its picture as image/png, not as a texture."""
    window, _ = drawer()
    shot = GLib.Bytes.new(png(tmp_path).read_bytes())
    window.entry.get_clipboard().set_content(
        Gdk.ContentProvider.new_for_bytes("image/png", shot)
    )

    window.entry.emit("paste-clipboard")
    until(lambda: tiles(window))

    assert tiles(window) == ["Pasted picture.png"]
    assert typed(window) == ""

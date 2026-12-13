"""How pictures and videos reach the composer: pasted, dropped or chosen
with the attach button (HLDD option A)."""

from __future__ import annotations

import time
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, Gio, GLib

from .conftest import texts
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


def copied(window, files: list[Gio.File]) -> None:
    window.entry.get_clipboard().set_content(
        Gdk.ContentProvider.new_for_value(Gdk.FileList.new_from_array(files))
    )
    window.entry.emit("paste-clipboard")


def test_copied_picture_files_paste_as_tiles(tmp_path: Path) -> None:
    window, _ = drawer()

    copied(window, [Gio.File.new_for_path(str(png(tmp_path)))])
    until(lambda: tiles(window))

    assert tiles(window) == ["shot.png"]
    assert typed(window) == ""


def test_copied_files_that_are_not_pictures_paste_as_their_paths(
    tmp_path: Path,
) -> None:
    window, _ = drawer()
    notes = tmp_path / "notes.txt"
    notes.write_text("hi")

    copied(window, [Gio.File.new_for_path(str(notes))])
    until(lambda: typed(window))

    assert typed(window) == str(notes)
    assert tiles(window) == []


def test_a_dropped_picture_shows_as_a_tile() -> None:
    window, _ = drawer()
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 4, 4)

    taken = window.composer.intake.dropped(
        None, Gdk.Texture.new_for_pixbuf(pixbuf), 0, 0
    )

    assert taken
    assert tiles(window) == ["Pasted picture.png"]


def test_a_drop_of_anything_else_is_refused() -> None:
    window, _ = drawer()

    assert not window.composer.intake.dropped(None, "text", 0, 0)


def test_the_attach_button_opens_the_dialog_over_the_window(monkeypatch) -> None:
    window, _ = drawer()
    opened: list[object] = []
    monkeypatch.setattr(window.composer.intake, "open_dialog", opened.append)

    window.composer.attach.emit("clicked")

    assert opened == [window]


def test_the_dialog_offers_pictures_and_videos(monkeypatch) -> None:
    from gi.repository import Gtk

    window, _ = drawer()
    shown: list[Gtk.FileDialog] = []
    monkeypatch.setattr(
        Gtk.FileDialog,
        "open_multiple",
        lambda dialog, _parent, _cancel, _done: shown.append(dialog),
    )

    window.composer.intake.open_dialog(window)

    offered = shown[0].get_default_filter().to_gvariant().unpack()
    assert offered[0] == "Pictures and videos"
    assert [mime for _kind, mime in offered[1]] == ["image/*", "video/*"]


class Finishing:
    """Stands in for a dialog or a clipboard as its read ends."""

    def __init__(self, files: list[Gio.File] | None = None) -> None:
        self.files = files

    def open_multiple_finish(self, _result: object) -> list[Gio.File]:
        if self.files is None:
            raise GLib.Error("Dismissed by user")
        return self.files

    def read_texture_finish(self, _result: object) -> None:
        raise GLib.Error("No picture")

    def read_value_finish(self, _result: object) -> None:
        raise GLib.Error("No files")


def test_files_chosen_in_the_dialog_show_as_tiles(tmp_path: Path) -> None:
    window, _ = drawer()

    window.composer.intake._dialog_closed(
        Finishing([Gio.File.new_for_path(str(png(tmp_path)))]), None
    )

    assert tiles(window) == ["shot.png"]


def test_a_dismissed_dialog_or_an_unread_clipboard_adds_nothing() -> None:
    window, _ = drawer()
    intake = window.composer.intake

    intake._dialog_closed(Finishing(), None)
    intake._texture_read(Finishing(), None)
    intake._files_read(Finishing(), None, window.entry)

    assert tiles(window) == []
    assert typed(window) == ""


def test_copied_files_that_are_not_pictures_paste_over_the_selection(
    tmp_path: Path,
) -> None:
    """Review of #191: they were put at the cursor, beside the selection."""
    window, _ = drawer()
    notes = tmp_path / "notes.txt"
    notes.write_text("hi")
    buffer = window.entry.get_buffer()
    buffer.set_text("hello world")
    buffer.select_range(buffer.get_iter_at_offset(6), buffer.get_end_iter())

    copied(window, [Gio.File.new_for_path(str(notes))])
    until(lambda: "world" not in typed(window))

    assert typed(window).startswith("hello ")
    assert "world" not in typed(window)
    assert str(notes) in typed(window)


def test_a_copied_web_address_of_a_picture_pastes_as_its_address() -> None:
    """Review of #191: it pasted nothing; only files on this computer can be
    attached."""
    window, _ = drawer()
    address = b"https://example.com/cat.png"
    window.entry.get_clipboard().set_content(
        Gdk.ContentProvider.new_union(
            [
                Gdk.ContentProvider.new_for_bytes(
                    "text/uri-list", GLib.Bytes.new(address + b"\r\n")
                ),
                Gdk.ContentProvider.new_for_bytes(
                    "text/plain;charset=utf-8", GLib.Bytes.new(address)
                ),
            ]
        )
    )

    window.entry.emit("paste-clipboard")
    until(lambda: typed(window))

    assert typed(window) == "https://example.com/cat.png"
    assert tiles(window) == []


def test_a_picture_that_also_comes_as_text_pastes_as_its_text() -> None:
    window, _ = drawer()
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 4, 4)
    window.entry.get_clipboard().set_content(
        Gdk.ContentProvider.new_union(
            [
                Gdk.ContentProvider.new_for_value(Gdk.Texture.new_for_pixbuf(pixbuf)),
                Gdk.ContentProvider.new_for_value("A1 B1"),
            ]
        )
    )

    window.entry.emit("paste-clipboard")
    until(lambda: typed(window))

    assert typed(window) == "A1 B1"
    assert tiles(window) == []


def test_a_dropped_file_that_is_not_on_this_computer_says_why() -> None:
    window, _ = drawer()
    remote = Gio.File.new_for_uri("https://example.com/cat.png")

    window.composer.intake.dropped(None, Gdk.FileList.new_from_array([remote]), 0, 0)

    assert "cat.png: Attach a file on this computer" in texts(window.composer)


def test_the_composer_takes_a_drop_before_its_text_view_can() -> None:
    """Review of #191: the text view takes dropped files as text, and as the
    deepest target it is asked first unless the composer captures the drop."""
    from gi.repository import Gtk

    window, _ = drawer()

    phase = window.composer.intake.drop_target.get_propagation_phase()

    assert phase == Gtk.PropagationPhase.CAPTURE

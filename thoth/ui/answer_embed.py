"""A picture or a video an answer shows, drawn from its file. Where the file
is, and which kind it is, is decided in thoth/markdown."""

import os
from collections.abc import Callable
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from thoth.markdown import Embed, embed_file, on_the_web

#: Has the service fetch an address, then calls back with the file it kept,
#: or with why there is none.
type Fetch = Callable[[str, Callable[[Path | str], None]], None]

#: Tall enough to see a screenshot, short enough to keep the answer readable.
_HEIGHT = 320
#: Larger than the drawer shows a picture either way, so a picture is never
#: decoded larger than shown.
_LARGEST_SIDE = 1600
#: Past any screenshot or photo, and far short of a picture whose header
#: alone would have the window take all memory to decode it.
_MOST_PIXELS = 80_000_000


def no_fetch(_address: str, done: Callable[[Path | str], None]) -> None:
    done("nothing here fetches it")


def fetch_through(
    fetched: Callable[[str], Path],
    background: Callable[
        [Callable[[], Path | str], Callable[[Path | str], None]], None
    ],
) -> Fetch:
    """Have the service fetch in the background, as a fetch could take as
    long as the download; a refusal comes back as its reason."""

    def fetch(address: str, done: Callable[[Path | str], None]) -> None:
        def work() -> Path | str:
            try:
                return fetched(address)
            except (ValueError, OSError) as error:
                return str(error)

        background(work, done)

    return fetch


def embed_widget(block: Embed, folder: Path, fetch: Fetch = no_fetch) -> Gtk.Widget:
    if on_the_web(block.source):
        return _fetched(block, fetch)
    return _from_file(block, embed_file(block.source, folder))


def _fetched(block: Embed, fetch: Fetch) -> Gtk.Widget:
    what = "Video" if block.kind == "video" else "Picture"
    place = Gtk.Box()
    loading = _note(f"Loading {what.lower()}: {block.source}")
    place.append(loading)

    def done(kept: Path | str) -> None:
        place.remove(loading)
        place.append(
            _note(f"{what} could not be downloaded: {block.source} ({kept})")
            if isinstance(kept, str)
            else _from_file(block, kept)
        )

    fetch(block.source, done)
    return place


def _from_file(block: Embed, file: Path | None) -> Gtk.Widget:
    what = "Video" if block.kind == "video" else "Picture"
    if file is None or not file.is_file():
        return _note(f"{what} not found: {block.source}")
    if not os.access(file, os.R_OK):
        return _note(f"{what} cannot be read: {block.source}")
    if block.kind == "video":
        video = Gtk.Video.new_for_filename(str(file))
        video.set_autoplay(False)
        return _shown(video)
    picture = _picture(file)
    if isinstance(picture, str):
        return _note(f"Picture {picture}: {block.source}")
    shown = Gtk.Picture.new_for_paintable(picture)
    shown.set_alternative_text(block.alt or None)
    shown.set_can_shrink(True)
    shown.set_content_fit(Gtk.ContentFit.SCALE_DOWN)
    return _shown(shown)


def _picture(file: Path) -> Gdk.Paintable | str:
    """The picture decoded no larger than it is shown, or what stops it."""
    found, width, height = GdkPixbuf.Pixbuf.get_file_info(str(file))
    if found is None:
        return "cannot be read"
    if width * height > _MOST_PIXELS:
        return "too large to show"
    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(file), min(width, _LARGEST_SIDE), min(height, _LARGEST_SIDE), True
        )
    except GLib.Error:
        pixbuf = None
    if pixbuf is None:
        return "cannot be read"
    memory = (
        Gdk.MemoryFormat.R8G8B8A8 if pixbuf.get_has_alpha() else Gdk.MemoryFormat.R8G8B8
    )
    return Gdk.MemoryTexture.new(
        pixbuf.get_width(),
        pixbuf.get_height(),
        memory,
        pixbuf.read_pixel_bytes(),
        pixbuf.get_rowstride(),
    )


def _shown(widget: Gtk.Widget) -> Gtk.Widget:
    widget.set_size_request(-1, _HEIGHT)
    widget.set_halign(Gtk.Align.START)
    widget.add_css_class("harness-embed")
    return widget


def _note(text: str) -> Gtk.Widget:
    note = Gtk.Label(label=text, xalign=0)
    note.add_css_class("harness-embed-note")
    return note

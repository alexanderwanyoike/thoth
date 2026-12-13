"""A picture or a video an answer shows, drawn from its file. Where the file
is, and which kind it is, is decided in thoth/markdown."""

import os
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from thoth.markdown import Embed, embed_file

#: Tall enough to see a screenshot, short enough to keep the answer readable.
_HEIGHT = 320
#: Larger than the drawer shows a picture either way, so a picture is never
#: decoded larger than shown.
_LARGEST_SIDE = 1600
#: Past any screenshot or photo, and far short of a picture whose header
#: alone would have the window take all memory to decode it.
_MOST_PIXELS = 80_000_000


def embed_widget(block: Embed, folder: Path) -> Gtk.Widget:
    what = "Video" if block.kind == "video" else "Picture"
    file = embed_file(block.source, folder)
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

"""A picture or a video an answer shows, drawn from its file. Where the file
is, and which kind it is, is decided in thoth/markdown."""

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from thoth.markdown import Embed, embed_file, on_the_web, site_of
from thoth.ui.video_face import VideoFace
from thoth.ui.videos import Videos


@dataclass(frozen=True)
class SiteToAllow:
    """A picture's site the person has not allowed yet; allow allows it and
    fetches the picture again."""

    site: str
    allow: Callable[[], None]


type Kept = Path | str | SiteToAllow
#: Has the service fetch an address, then calls back with the file it kept,
#: why there is none, or the site to allow first.
type Fetch = Callable[[str, Callable[[Kept], None]], None]


class WebPictures(Protocol):
    def allowed(self, site: str) -> bool: ...

    def allow(self, site: str) -> None: ...

    def fetched(self, address: str) -> Path: ...


#: Tall enough to see a screenshot, short enough to keep the answer readable.
_HEIGHT = 320
#: The least a video takes before its first frame says how wide it is.
_VIDEO_WIDTH = 240
#: Larger than the drawer shows a picture either way, so a picture is never
#: decoded larger than shown.
_LARGEST_SIDE = 1600
#: Past any screenshot or photo, and far short of a picture whose header
#: alone would have the window take all memory to decode it.
_MOST_PIXELS = 80_000_000


def no_fetch(_address: str, done: Callable[[Kept], None]) -> None:
    done("nothing here fetches it")


def fetch_through(
    pictures: Callable[[], WebPictures],
    background: Callable[[Callable[[], Kept], Callable[[Kept], None]], None],
) -> Fetch:
    """Have the service fetch in the background, as a fetch could take as
    long as the download; a refusal comes back as its reason."""

    def fetch(address: str, done: Callable[[Kept], None]) -> None:
        site = site_of(address)

        def work(allow: bool) -> Kept:
            try:
                if allow:
                    pictures().allow(site)
                elif not pictures().allowed(site):
                    return SiteToAllow(
                        site, lambda: background(lambda: work(True), done)
                    )
                return pictures().fetched(address)
            except (ValueError, OSError) as error:
                return str(error)

        background(lambda: work(False), done)

    return fetch


def embed_widget(
    block: Embed, folder: Path, videos: Videos, fetch: Fetch = no_fetch
) -> Gtk.Widget:
    if on_the_web(block.source):
        return _fetched(block, videos, fetch)
    return _from_file(block, embed_file(block.source, folder), videos)


def _fetched(block: Embed, videos: Videos, fetch: Fetch) -> Gtk.Widget:
    what = "Video" if block.kind == "video" else "Picture"
    place = Gtk.Box()

    def loading() -> None:
        _show_in(place, _note(f"Loading {what.lower()}: {block.source}"))

    def done(kept: Kept) -> None:
        if isinstance(kept, SiteToAllow):
            _show_in(place, _ask(kept, loading))
        elif isinstance(kept, str):
            failed = f"{what} could not be downloaded: {block.source} ({kept})"
            _show_in(place, _note(failed))
        else:
            _show_in(place, _from_file(block, kept, videos))

    loading()
    fetch(block.source, done)
    return place


def _show_in(place: Gtk.Box, widget: Gtk.Widget) -> None:
    while (child := place.get_first_child()) is not None:
        place.remove(child)
    place.append(widget)


def _ask(to_allow: SiteToAllow, loading: Callable[[], None]) -> Gtk.Widget:
    card = Gtk.Box(spacing=8)
    card.append(_note(f"Show pictures from {to_allow.site}?"))
    show = Gtk.Button(label="Show")

    def clicked(_button: Gtk.Button) -> None:
        loading()
        to_allow.allow()

    show.connect("clicked", clicked)
    card.append(show)
    return card


def _from_file(block: Embed, file: Path | None, videos: Videos) -> Gtk.Widget:
    what = "Video" if block.kind == "video" else "Picture"
    if file is None or not file.is_file():
        return _note(f"{what} not found: {block.source}")
    if not os.access(file, os.R_OK):
        return _note(f"{what} cannot be read: {block.source}")
    if block.kind == "video":
        face = _shown(VideoFace(file, block.alt or Path(block.source).name, videos))
        face.set_size_request(_VIDEO_WIDTH, _HEIGHT)
        return face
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

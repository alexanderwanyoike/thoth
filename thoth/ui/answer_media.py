"""A picture or a video an answer shows, drawn from its file. Where the file
is, and which kind it is, is decided in thoth/markdown."""

from pathlib import Path

from gi.repository import Gtk

from thoth.markdown import Media, media_file

#: Tall enough to see a screenshot, short enough to keep the answer readable.
_HEIGHT = 320


def media_widget(block: Media, folder: Path) -> Gtk.Widget:
    file = media_file(block.source, folder)
    if file is None or not file.is_file():
        what = "Video" if block.kind == "video" else "Picture"
        missing = Gtk.Label(label=f"{what} not found: {block.source}", xalign=0)
        missing.add_css_class("harness-media-missing")
        return missing
    shown: Gtk.Widget
    if block.kind == "video":
        shown = Gtk.Video.new_for_filename(str(file))
        shown.set_autoplay(False)
    else:
        picture = Gtk.Picture.new_for_filename(str(file))
        picture.set_alternative_text(block.alt or None)
        picture.set_can_shrink(True)
        picture.set_content_fit(Gtk.ContentFit.SCALE_DOWN)
        shown = picture
    shown.set_size_request(-1, _HEIGHT)
    shown.set_halign(Gtk.Align.START)
    shown.add_css_class("harness-media")
    return shown

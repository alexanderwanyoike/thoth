from math import ceil
from pathlib import Path

from gi.repository import Adw, Gdk, GdkPixbuf, GLib, Gtk

from thoth.engine import Attachment
from thoth.ui.pixbuf_texture import texture_of

#: A tile's side, in pixels (HLDD option A); the Skins round and frame it.
SIDE = 64


def _thumbnail(path: Path) -> Gdk.Texture | None:
    """The picture scaled and cropped to fill a tile; a Gtk.Picture of the
    whole picture would ask for the picture's own size."""
    try:
        face = _square(path)
    except GLib.Error, TypeError:
        return None
    if face is None:
        return None
    return texture_of(face)


def _square(path: Path) -> GdkPixbuf.Pixbuf | None:
    """The middle square of the picture, SIDE pixels across. A large picture
    is scaled down as it is read; a small one is cut first and then scaled up,
    so a thin one is never scaled up whole."""
    _format, width, height = GdkPixbuf.Pixbuf.get_file_info(str(path))
    short = min(width, height)
    if short >= SIDE:
        scale = SIDE / short
        whole = GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(path), ceil(width * scale), ceil(height * scale), False
        )
        cut = SIDE
    else:
        whole = GdkPixbuf.Pixbuf.new_from_file(str(path))
        cut = short
    if whole is None:
        return None
    left = (whole.get_width() - cut) // 2
    top = (whole.get_height() - cut) // 2
    square = whole.new_subpixbuf(left, top, cut, cut)
    return square.scale_simple(SIDE, SIDE, GdkPixbuf.InterpType.BILINEAR)


class AttachmentTile(Gtk.Overlay):
    """One picture or video in the composer, with a button to remove it."""

    def __init__(self, attachment: Attachment) -> None:
        super().__init__(tooltip_text=attachment.name)
        self.attachment = attachment
        self.add_css_class("harness-attachment-tile")
        self.set_size_request(SIDE, SIDE)
        # The Skin rounds the tile; the picture must not draw past its corners.
        self.set_overflow(Gtk.Overflow.HIDDEN)
        self.set_child(self._face(attachment))
        self.remove_button = Gtk.Button(
            icon_name="window-close-symbolic",
            tooltip_text=f"Remove {attachment.name}",
            halign=Gtk.Align.END,
            valign=Gtk.Align.START,
        )
        self.remove_button.add_css_class("harness-attachment-remove")
        self.add_overlay(self.remove_button)

    @staticmethod
    def _face(attachment: Attachment) -> Gtk.Widget:
        picture = (
            _thumbnail(attachment.path)
            if attachment.mime.startswith("image/")
            else None
        )
        if picture is not None:
            return Gtk.Picture(paintable=picture, can_shrink=True)
        if attachment.mime.startswith("video/"):
            return _video_face(_stream(attachment.path))
        face = Gtk.Image(icon_name="image-x-generic-symbolic", pixel_size=32)
        face.set_size_request(SIDE, SIDE)
        return face


def _stream(path: Path) -> Gtk.MediaStream:
    """The video, read but not played; its first frame shows once read."""
    return Gtk.MediaFile.new_for_filename(str(path))


def _video_face(stream: Gtk.MediaStream) -> Gtk.Widget:
    """The first frame, a play mark and the length (card 6)."""
    face = Gtk.Overlay()
    face.set_child(
        _held_to_side(Gtk.Picture(paintable=stream, content_fit=Gtk.ContentFit.COVER))
    )
    mark = Gtk.Image(
        icon_name="media-playback-start-symbolic",
        pixel_size=20,
        halign=Gtk.Align.CENTER,
        valign=Gtk.Align.CENTER,
    )
    mark.add_css_class("harness-attachment-play")
    face.add_overlay(mark)
    length = Gtk.Label(halign=Gtk.Align.START, valign=Gtk.Align.END)
    length.add_css_class("harness-attachment-length")
    face.add_overlay(length)

    # The stream comes in as the handler's argument: a closure over it would
    # be a cycle that keeps the video open until Python's collector runs.
    def prepared(prepared_stream: Gtk.MediaStream, _spec: object) -> None:
        # A video GStreamer cannot read is prepared too, with no length.
        if prepared_stream.is_prepared() and prepared_stream.get_duration() > 0:
            length.set_text(length_of(prepared_stream.get_duration()))

    stream.connect("notify::prepared", prepared)
    prepared(stream, None)
    face.set_size_request(SIDE, SIDE)
    return face


def length_of(microseconds: int) -> str:
    """A video's length as m:ss, or h:mm:ss from an hour."""
    seconds = microseconds // 1_000_000
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02}:{seconds:02}"
    return f"{minutes}:{seconds:02}"


def _held_to_side(child: Gtk.Widget) -> Gtk.Widget:
    """``child`` held to SIDE pixels each way: a picture of a video asks for
    the video's own size, and the tile must not grow to it."""
    across = Adw.Clamp(
        child=child,
        maximum_size=SIDE,
        tightening_threshold=SIDE,
        orientation=Gtk.Orientation.HORIZONTAL,
    )
    return Adw.Clamp(
        child=across,
        maximum_size=SIDE,
        tightening_threshold=SIDE,
        orientation=Gtk.Orientation.VERTICAL,
    )

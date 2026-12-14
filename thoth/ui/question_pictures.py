from math import ceil

from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango

from thoth.engine import Attachment
from thoth.ui.kept_bytes import kept_bytes
from thoth.ui.picture_viewer import PictureViewer
from thoth.ui.pixbuf_texture import texture_of

#: The largest a question's picture is drawn (card 5).
WIDTH, HEIGHT = 240, 160
VIDEO_WIDTH = 360


def _fitted(data: bytes, largest: tuple[int, int]) -> GdkPixbuf.Pixbuf | None:
    """The picture scaled down to fit ``largest``, never up."""
    try:
        loader = GdkPixbuf.PixbufLoader()
        loader.write(data)
        loader.close()
    except GLib.Error:
        return None
    whole = loader.get_pixbuf()
    if whole is None or whole.get_width() <= 0 or whole.get_height() <= 0:
        return None
    width, height = whole.get_width(), whole.get_height()
    most_wide, most_high = largest
    scale = min(most_wide / width, most_high / height, 1)
    # Rounding up keeps a thin picture at least a pixel; min keeps the cap.
    return whole.scale_simple(
        min(most_wide, ceil(width * scale)),
        min(most_high, ceil(height * scale)),
        GdkPixbuf.InterpType.BILINEAR,
    )


class QuestionPictures(Adw.WrapBox):
    """The pictures and videos a question was sent with, above its text, each
    scaled down to fit ``largest``."""

    def __init__(
        self,
        largest: tuple[int, int] = (WIDTH, HEIGHT),
        halign: Gtk.Align = Gtk.Align.END,
    ) -> None:
        super().__init__(
            child_spacing=6,
            line_spacing=6,
            align=1.0 if halign == Gtk.Align.END else 0.0,
            halign=halign,
            visible=False,
        )
        self._largest = largest
        self.add_css_class("harness-question-pictures")
        self._shown: tuple[Attachment, ...] = ()
        #: The picture open at full size, if any.
        self.viewer: PictureViewer | None = None

    def draw(self, attachments: tuple[Attachment, ...]) -> None:
        if attachments == self._shown:
            return
        self._shown = attachments
        while (child := self.get_first_child()) is not None:
            self.remove(child)
        for attachment in attachments:
            self.append(self._drawn(attachment))
        self.set_visible(bool(attachments))

    def _drawn(self, attachment: Attachment) -> Gtk.Widget:
        if attachment.mime.startswith("video/") and _kept(attachment):
            return _player(attachment)
        data = (
            kept_bytes(attachment.path)
            if attachment.mime.startswith("image/")
            else None
        )
        fitted = _fitted(data, self._largest) if data is not None else None
        if fitted is None:
            return _tile(attachment)
        opener = Gtk.Button(tooltip_text=attachment.name)
        opener.add_css_class("flat")
        opener.add_css_class("harness-question-picture")
        # The Skin rounds the picture; it must not draw past the corners.
        opener.set_overflow(Gtk.Overflow.HIDDEN)
        opener.set_child(Gtk.Picture(paintable=texture_of(fitted), can_shrink=False))
        opener.connect("clicked", _open, attachment)
        return opener

    def open(self, attachment: Attachment) -> None:
        """Show a picture whole, in a window of its own."""
        data = kept_bytes(attachment.path)
        if data is None:
            return
        try:
            whole = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
        except GLib.Error:
            return
        root = self.get_root()
        self.viewer = PictureViewer(
            whole, attachment.name, root if isinstance(root, Gtk.Window) else None
        )
        # A viewer is unmapped whether it is closed or destroyed with its
        # window; the destroy signal waits for every reference to go.
        self.viewer.connect("unmap", self._closed)
        self.viewer.present()

    def _closed(self, _viewer: PictureViewer) -> None:
        self.viewer = None


def _open(opener: Gtk.Button, attachment: Attachment) -> None:
    # Found from the button, as a turn's pencil finds its turn: held, it and
    # the videos beside the picture would never be let go.
    pictures = opener.get_ancestor(QuestionPictures)
    assert isinstance(pictures, QuestionPictures)
    pictures.open(attachment)


def _tile(attachment: Attachment) -> Gtk.Widget:
    """A picture or video that cannot be drawn: no longer kept, not a regular
    file, or not what its name says."""
    tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    tile.add_css_class("harness-question-file")
    tile.append(Gtk.Image(icon_name="image-missing-symbolic", pixel_size=24))
    name = Gtk.Label(
        label=attachment.name, max_width_chars=18, ellipsize=Pango.EllipsizeMode.END
    )
    tile.append(name)
    gone = Gtk.Label(label="No longer kept")
    gone.add_css_class("harness-meta")
    tile.append(gone)
    return tile


def _kept(attachment: Attachment) -> bool:
    """A kept copy is a regular file; a link in its place is not followed."""
    return attachment.path.is_file() and not attachment.path.is_symlink()


def _player(attachment: Attachment) -> Gtk.Widget:
    """A video with its controls, still until the person plays it (card 6)."""
    player = Gtk.Video(
        file=Gio.File.new_for_path(str(attachment.path)),
        autoplay=False,
        tooltip_text=attachment.name,
    )
    # Gtk.Video plays on when it is no longer shown; its sound must not.
    player.connect("unmap", _pause)
    player.add_css_class("harness-question-video")
    player.set_overflow(Gtk.Overflow.HIDDEN)
    player.set_size_request(WIDTH, HEIGHT)
    # A recording asks for its own size, 1280 wide or more.
    return Adw.Clamp(
        child=player,
        maximum_size=VIDEO_WIDTH,
        tightening_threshold=VIDEO_WIDTH,
        halign=Gtk.Align.END,
    )


def _pause(player: Gtk.Video) -> None:
    stream = player.get_media_stream()
    if stream is not None:
        stream.pause()


def pause_videos(root: Gtk.Widget) -> None:
    """Pause every video drawn under ``root``."""
    if isinstance(root, Gtk.Video):
        _pause(root)
    child = root.get_first_child()
    while child is not None:
        pause_videos(child)
        child = child.get_next_sibling()

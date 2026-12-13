from math import ceil

from gi.repository import Adw, GdkPixbuf, Gio, GLib, Gtk, Pango

from thoth.engine import Attachment
from thoth.ui.picture_viewer import PictureViewer
from thoth.ui.pixbuf_texture import texture_of

#: The largest a question's picture is drawn (card 5).
WIDTH, HEIGHT = 240, 160
VIDEO_WIDTH = 360


def _fitted(attachment: Attachment) -> GdkPixbuf.Pixbuf | None:
    """The picture scaled down to fit WIDTH by HEIGHT, never up."""
    # A kept copy is a regular file; a link in its place is not followed.
    if attachment.path.is_symlink():
        return None
    try:
        _format, width, height = GdkPixbuf.Pixbuf.get_file_info(str(attachment.path))
        if width <= 0 or height <= 0:
            return None
        scale = min(WIDTH / width, HEIGHT / height, 1)
        return GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(attachment.path), ceil(width * scale), ceil(height * scale), False
        )
    except GLib.Error, TypeError:
        return None


class QuestionPictures(Gtk.Box):
    """The pictures and videos a question was sent with, above its text."""

    def __init__(self) -> None:
        super().__init__(spacing=6, halign=Gtk.Align.END, visible=False)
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
        fitted = _fitted(attachment) if attachment.mime.startswith("image/") else None
        if fitted is None:
            return _tile(attachment)
        opener = Gtk.Button(tooltip_text=attachment.name)
        opener.add_css_class("flat")
        opener.add_css_class("harness-question-picture")
        # The Skin rounds the picture; it must not draw past the corners.
        opener.set_overflow(Gtk.Overflow.HIDDEN)
        opener.set_child(Gtk.Picture(paintable=texture_of(fitted), can_shrink=False))
        opener.connect("clicked", lambda _b: self._open(attachment))
        return opener

    def _open(self, attachment: Attachment) -> None:
        root = self.get_root()
        self.viewer = PictureViewer(
            attachment.path,
            attachment.name,
            root if isinstance(root, Gtk.Window) else None,
        )
        self.viewer.present()


def _tile(attachment: Attachment) -> Gtk.Widget:
    """A file that cannot be drawn: a video for now, or one no longer kept."""
    tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    tile.add_css_class("harness-question-file")
    video = attachment.mime.startswith("video/") and attachment.path.is_file()
    tile.append(
        Gtk.Image(
            icon_name="video-x-generic-symbolic" if video else "image-missing-symbolic",
            pixel_size=24,
        )
    )
    name = Gtk.Label(
        label=attachment.name, max_width_chars=18, ellipsize=Pango.EllipsizeMode.END
    )
    tile.append(name)
    if not video:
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

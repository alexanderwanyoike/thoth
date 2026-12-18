import stat
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from pathlib import Path

from gi.repository import Adw, Gdk, GdkPixbuf, GLib, Gtk, Pango

from thoth.background import Background
from thoth.engine import Attachment
from thoth.ui.kept_bytes import kept_bytes
from thoth.ui.picture_viewer import PictureViewer
from thoth.ui.pixbuf_texture import texture_of
from thoth.ui.video_face import VideoFace
from thoth.ui.videos import Videos

#: The largest a question's picture is drawn (card 5).
WIDTH, HEIGHT = 240, 160
VIDEO_WIDTH = 360
#: Max scaled thumbnails kept in memory so switching back skips decoding.
_THUMB_CACHE_MAX = 128
#: Images larger than this decode off the GTK main thread when background is set.
_ASYNC_MIN_BYTES = 64 * 1024
#: Bounded pool prevents burst image decodes from starving the GTK main thread.
_DECODE_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="thoth-thumb")

type _ThumbKey = tuple[str, int, int, tuple[int, int]]
_THUMB_CACHE: OrderedDict[_ThumbKey, Gdk.Texture] = OrderedDict()


def _thumb_key(path: Path, largest: tuple[int, int]) -> _ThumbKey | None:
    try:
        info = path.lstat()
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    return (str(path), info.st_mtime_ns, info.st_size, largest)


def _cached_texture(key: _ThumbKey | None) -> Gdk.Texture | None:
    if key is None:
        return None
    texture = _THUMB_CACHE.get(key)
    if texture is not None:
        _THUMB_CACHE.move_to_end(key)
    return texture


def _store_texture(key: _ThumbKey | None, texture: Gdk.Texture) -> None:
    if key is None:
        return
    _THUMB_CACHE[key] = texture
    _THUMB_CACHE.move_to_end(key)
    while len(_THUMB_CACHE) > _THUMB_CACHE_MAX:
        _THUMB_CACHE.popitem(last=False)


def _fitted(data: bytes, largest: tuple[int, int]) -> GdkPixbuf.Pixbuf | None:
    """The picture scaled down to fit ``largest`` while decoding, never up."""
    most_wide, most_high = largest
    try:
        loader = GdkPixbuf.PixbufLoader()

        def size_prepared(
            _loader: GdkPixbuf.PixbufLoader, width: int, height: int
        ) -> None:
            if width > 0 and height > 0:
                scale = min(most_wide / width, most_high / height, 1)
                loader.set_size(
                    min(most_wide, ceil(width * scale)),
                    min(most_high, ceil(height * scale)),
                )

        loader.connect("size-prepared", size_prepared)
        loader.write(data)
        loader.close()
    except GLib.Error:
        return None
    whole = loader.get_pixbuf()
    if whole is None or whole.get_width() <= 0 or whole.get_height() <= 0:
        return None
    return whole


def _load_pixbuf(
    attachment: Attachment, largest: tuple[int, int]
) -> GdkPixbuf.Pixbuf | None:
    data = kept_bytes(attachment.path) if attachment.mime.startswith("image/") else None
    return _fitted(data, largest) if data is not None else None


def _picture_button(attachment: Attachment, texture: Gdk.Texture) -> Gtk.Button:
    opener = Gtk.Button(tooltip_text=attachment.name)
    opener.add_css_class("flat")
    opener.add_css_class("harness-question-picture")
    # The Skin rounds the picture; it must not draw past the corners.
    opener.set_overflow(Gtk.Overflow.HIDDEN)
    opener.set_child(Gtk.Picture(paintable=texture, can_shrink=False))
    opener.connect("clicked", _open, attachment)
    return opener


class QuestionPictures(Adw.WrapBox):
    """The pictures and videos a question was sent with, above its text, each
    scaled down to fit ``largest``."""

    def __init__(
        self,
        videos: Videos,
        largest: tuple[int, int] = (WIDTH, HEIGHT),
        halign: Gtk.Align = Gtk.Align.END,
        background: Background | None = None,
    ) -> None:
        super().__init__(
            child_spacing=6,
            line_spacing=6,
            align=1.0 if halign == Gtk.Align.END else 0.0,
            halign=halign,
            visible=False,
        )
        self._videos = videos
        self._largest = largest
        self._background = background
        self.add_css_class("harness-question-pictures")
        self._shown: tuple[Attachment, ...] = ()
        #: The picture open at full size, if any.
        self.viewer: PictureViewer | None = None

    @property
    def has_video(self) -> bool:
        return any(shown.mime.startswith("video/") for shown in self._shown)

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
            return _player(attachment, self._videos)
        if not attachment.mime.startswith("image/"):
            return _tile(attachment)
        return self._drawn_image(attachment)

    def _drawn_image(self, attachment: Attachment) -> Gtk.Widget:
        key = _thumb_key(attachment.path, self._largest)
        if key is None:
            return _tile(attachment)
        if (cached := _cached_texture(key)) is not None:
            return _picture_button(attachment, cached)
        if self._background is not None and key[2] >= _ASYNC_MIN_BYTES:
            return self._load_async(attachment, key)
        fitted = _load_pixbuf(attachment, self._largest)
        if fitted is None:
            return _tile(attachment)
        texture = texture_of(fitted)
        _store_texture(key, texture)
        return _picture_button(attachment, texture)

    def _load_async(self, attachment: Attachment, key: _ThumbKey) -> Gtk.Widget:
        slot = Gtk.Box()
        largest = self._largest

        def finish(fitted: GdkPixbuf.Pixbuf | None) -> bool:
            if fitted is None:
                if slot.get_parent() is not None:
                    slot.append(_tile(attachment))
                return False
            texture = texture_of(fitted)
            _store_texture(key, texture)
            if slot.get_parent() is not None:
                slot.append(_picture_button(attachment, texture))
            return False

        def decode() -> None:
            fitted = _load_pixbuf(attachment, largest)
            GLib.idle_add(finish, fitted)

        _DECODE_POOL.submit(decode)
        return slot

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


def _player(attachment: Attachment, videos: Videos) -> Gtk.Widget:
    """A video, still until the person plays it (card 6)."""
    face = VideoFace(attachment.path, attachment.name, videos)
    face.add_css_class("harness-question-video")
    face.set_overflow(Gtk.Overflow.HIDDEN)
    face.set_size_request(WIDTH, HEIGHT)
    # A recording asks for its own size, 1280 wide or more.
    return Adw.Clamp(
        child=face,
        maximum_size=VIDEO_WIDTH,
        tightening_threshold=VIDEO_WIDTH,
        halign=Gtk.Align.END,
    )

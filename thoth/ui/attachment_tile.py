from math import ceil
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from thoth.engine import Attachment

#: A tile's side, in pixels (HLDD option A); the Skins round and frame it.
SIDE = 64


def _thumbnail(path: Path) -> Gdk.Texture | None:
    """The picture scaled and cropped to fill a tile; a Gtk.Picture of the
    whole picture would ask for the picture's own size."""
    try:
        _format, width, height = GdkPixbuf.Pixbuf.get_file_info(str(path))
        scale = SIDE / min(width, height)
        whole = GdkPixbuf.Pixbuf.new_from_file_at_scale(
            str(path), ceil(width * scale), ceil(height * scale), False
        )
    except GLib.Error, TypeError, ZeroDivisionError:
        return None
    if whole is None:
        return None
    left = (whole.get_width() - SIDE) // 2
    top = (whole.get_height() - SIDE) // 2
    face = whole.new_subpixbuf(left, top, SIDE, SIDE).copy()
    if face is None:
        return None
    memory = (
        Gdk.MemoryFormat.R8G8B8A8 if face.get_has_alpha() else Gdk.MemoryFormat.R8G8B8
    )
    return Gdk.MemoryTexture.new(
        SIDE, SIDE, memory, face.read_pixel_bytes(), face.get_rowstride()
    )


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
        self.remove = Gtk.Button(
            icon_name="window-close-symbolic",
            tooltip_text=f"Remove {attachment.name}",
            halign=Gtk.Align.END,
            valign=Gtk.Align.START,
        )
        self.remove.add_css_class("harness-attachment-remove")
        self.add_overlay(self.remove)

    @staticmethod
    def _face(attachment: Attachment) -> Gtk.Widget:
        picture = (
            _thumbnail(attachment.path)
            if attachment.mime.startswith("image/")
            else None
        )
        if picture is not None:
            return Gtk.Picture(paintable=picture, can_shrink=True)
        icon = (
            "video-x-generic-symbolic"
            if attachment.mime.startswith("video/")
            else "image-x-generic-symbolic"
        )
        face = Gtk.Image(icon_name=icon, pixel_size=32)
        face.set_size_request(SIDE, SIDE)
        return face

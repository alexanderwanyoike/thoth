from gi.repository import Gio, Gtk

from thoth.engine import Attachment

#: A tile's side, in pixels (HLDD option A); the Skins round and frame it.
SIDE = 64


class AttachmentTile(Gtk.Overlay):
    """One picture or video in the composer, with a button to remove it."""

    def __init__(self, attachment: Attachment) -> None:
        super().__init__(tooltip_text=attachment.name)
        self.attachment = attachment
        self.add_css_class("harness-attachment-tile")
        self.set_size_request(SIDE, SIDE)
        # The Skin rounds the tile; the picture must not draw past its corners.
        self.set_overflow(Gtk.Overflow.HIDDEN)
        if attachment.mime.startswith("image/"):
            face: Gtk.Widget = Gtk.Picture(
                file=Gio.File.new_for_path(str(attachment.path)),
                content_fit=Gtk.ContentFit.COVER,
            )
        else:
            face = Gtk.Image(icon_name="video-x-generic-symbolic", pixel_size=32)
        face.set_size_request(SIDE, SIDE)
        self.set_child(face)
        self.remove = Gtk.Button(
            icon_name="window-close-symbolic",
            tooltip_text=f"Remove {attachment.name}",
            halign=Gtk.Align.END,
            valign=Gtk.Align.START,
        )
        self.remove.add_css_class("harness-attachment-remove")
        self.add_overlay(self.remove)

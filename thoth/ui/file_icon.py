"""A file's icon, as GTK knows it for the file's content type."""

from gi.repository import Gio, Gtk


def file_icon(name: str) -> Gtk.Image:
    """GTK's own symbolic icon for the file's content type."""
    kind, _uncertain = Gio.content_type_guess(name, None)
    return Gtk.Image(gicon=Gio.content_type_get_symbolic_icon(kind))

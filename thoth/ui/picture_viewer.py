from pathlib import Path

from gi.repository import Gdk, Gio, Gtk

#: How much of the screen a picture may fill.
SHARE = 0.9


class PictureViewer(Gtk.Window):
    """One picture at full size, fitted to the screen; Escape closes it."""

    def __init__(self, path: Path, name: str, parent: Gtk.Window | None) -> None:
        super().__init__(title=name, transient_for=parent, modal=True)
        self.add_css_class("harness-picture-viewer")
        picture = Gtk.Picture(
            file=Gio.File.new_for_path(str(path)), content_fit=Gtk.ContentFit.CONTAIN
        )
        self.set_child(picture)
        width, height = _screen(parent)
        self.set_default_size(int(width * SHARE), int(height * SHARE))
        keys = Gtk.EventControllerKey()
        keys.connect(
            "key-pressed", lambda _c, key, _code, _state: self.close_on_key(key)
        )
        self.add_controller(keys)

    def close_on_key(self, key: int) -> bool:
        if key == Gdk.KEY_Escape:
            self.close()
            return True
        return False


def _screen(parent: Gtk.Window | None) -> tuple[int, int]:
    display = Gdk.Display.get_default()
    surface = parent.get_surface() if parent is not None else None
    monitor = (
        display.get_monitor_at_surface(surface)
        if display is not None and surface is not None
        else None
    )
    if monitor is None:
        return 1280, 800
    area = monitor.get_geometry()
    return area.width, area.height

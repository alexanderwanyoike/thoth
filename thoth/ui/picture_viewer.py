from gi.repository import Gdk, Gtk

#: How much of the screen a picture may fill.
SHARE = 0.9


class PictureViewer(Gtk.Window):
    """One picture at its own size, or scaled down to fit the screen; Escape
    closes it."""

    def __init__(
        self, whole: Gdk.Texture, name: str, parent: Gtk.Window | None
    ) -> None:
        super().__init__(
            title=name, transient_for=parent, modal=True, destroy_with_parent=True
        )
        self.add_css_class("harness-picture-viewer")
        picture = Gtk.Picture(paintable=whole, content_fit=Gtk.ContentFit.SCALE_DOWN)
        self.set_child(picture)
        screen_width, screen_height = _screen(parent)
        largest_width, largest_height = screen_width * SHARE, screen_height * SHARE
        width, height = whole.get_width(), whole.get_height()
        scale = min(largest_width / width, largest_height / height, 1)
        self.set_default_size(max(1, int(width * scale)), max(1, int(height * scale)))
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", _key)
        self.add_controller(keys)

    def close_on_key(self, key: int) -> bool:
        if key == Gdk.KEY_Escape:
            self.close()
            return True
        return False


def _key(
    keys: Gtk.EventControllerKey, key: int, _code: int, _state: Gdk.ModifierType
) -> bool:
    # Found from the controller: a viewer its own controller holds never goes.
    viewer = keys.get_widget()
    assert isinstance(viewer, PictureViewer)
    return viewer.close_on_key(key)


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

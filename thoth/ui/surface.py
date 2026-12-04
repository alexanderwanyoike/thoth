"""The drawer's surface, which the Skin shapes."""

from gi.repository import Gtk


def surface(child: Gtk.Widget) -> Gtk.Box:
    """``child`` on the surface. The window around it stays transparent, and
    children are clipped to the surface's rounded corners."""
    shaped = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL,
        overflow=Gtk.Overflow.HIDDEN,
        hexpand=True,
    )
    shaped.add_css_class("harness-surface")
    shaped.append(child)
    return shaped

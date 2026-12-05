"""The drawer's left edge, which resizes it: the drawer is anchored to the
screen's right edge, and the window manager does the dragging."""

from typing import cast

from gi.repository import Gdk, Graphene, Gtk


class ResizeEdge(Gtk.Box):
    def __init__(self, window: Gtk.Window) -> None:
        super().__init__(width_request=8, cursor=Gdk.Cursor.new_from_name("ew-resize"))
        self._window = window
        drag = Gtk.GestureClick()
        drag.connect("pressed", self._pressed)
        self.add_controller(drag)

    def _pressed(
        self, gesture: Gtk.GestureClick, _presses: int, x: float, y: float
    ) -> None:
        surface = self._window.get_surface()
        if surface is None:
            return
        found, point = self.compute_point(self._window, Graphene.Point().init(x, y))
        if not found:
            return
        # A window's surface is a toplevel, which GDK types only as a Surface.
        cast(Gdk.Toplevel, surface).begin_resize(
            Gdk.SurfaceEdge.WEST,
            gesture.get_current_event_device(),
            gesture.get_current_button(),
            point.x,
            point.y,
            gesture.get_current_event_time(),
        )

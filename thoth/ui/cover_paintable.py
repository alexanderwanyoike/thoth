import weakref
from typing import cast

from gi.repository import Gdk, GObject, Graphene, Gtk


class CoverPaintable(GObject.Object, Gdk.Paintable):
    """Another paintable, a video's frames say, drawn to fill a square of
    ``side`` pixels and cropped to it. A Gtk.Picture of the video itself would
    ask for the video's own size."""

    def __init__(self, inner: Gdk.Paintable, side: int) -> None:
        super().__init__()
        self._inner = inner
        self._side = side
        # Weakly: the inner paintable holds its handlers, and a handler that
        # held this would be a cycle through the inner paintable.
        inner.connect("invalidate-contents", _redraw, weakref.ref(self))

    def do_get_intrinsic_width(self) -> int:
        return self._side

    def do_get_intrinsic_height(self) -> int:
        return self._side

    def do_snapshot(self, given: Gdk.Snapshot, width: float, height: float) -> None:
        # GTK always passes its own Snapshot; Gdk's type has no drawing calls.
        snapshot = cast(Gtk.Snapshot, given)
        inner_width = self._inner.get_intrinsic_width() or width
        inner_height = self._inner.get_intrinsic_height() or height
        scale = max(width / inner_width, height / inner_height)
        drawn_width, drawn_height = inner_width * scale, inner_height * scale
        snapshot.push_clip(Graphene.Rect().init(0, 0, width, height))
        snapshot.save()
        snapshot.translate(
            Graphene.Point().init(
                (width - drawn_width) / 2, (height - drawn_height) / 2
            )
        )
        self._inner.snapshot(snapshot, drawn_width, drawn_height)
        snapshot.restore()
        snapshot.pop()


def _redraw(_inner: Gdk.Paintable, cover: weakref.ref[CoverPaintable]) -> None:
    if (alive := cover()) is not None:
        alive.invalidate_contents()

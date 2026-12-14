"""The still frame a video shows until it is played."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import cast

from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Graphene, Gtk

from thoth.ui.pixbuf_texture import texture_of
from thoth.ui.still_reader import StillReader
from thoth.ui.video_face import VideoFace
from thoth.ui.videos import Videos

from .conftest import settle, widgets


class Stream(Gtk.MediaStream, Gdk.Paintable):
    """A video GStreamer has read the first frame of; CI has no decoders.

    It names Gdk.Paintable again for its methods to be its own: without, they
    replace those of every other fake stream in the process."""

    def __init__(self, width: int, height: int) -> None:
        super().__init__()
        self._width, self._height = width, height

    def do_get_current_image(self) -> Gdk.Paintable:
        # As decoded: wide, whichever way the video says to turn it.
        frame = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1280, 640)
        return texture_of(frame)

    def do_get_intrinsic_width(self) -> int:
        return self._width

    def do_get_intrinsic_height(self) -> int:
        return self._height

    def do_snapshot(self, snapshot: Gdk.Snapshot, width: float, height: float) -> None:
        black = Gdk.RGBA()
        black.parse("black")
        cast(Gtk.Snapshot, snapshot).append_color(
            black, Graphene.Rect().init(0, 0, width, height)
        )


class Opened:
    """Opens streams, and counts those open now and the most ever at once."""

    def __init__(
        self,
        ready: Callable[[Path], bool] = lambda _path: True,
        size: tuple[int, int] = (1280, 640),
    ) -> None:
        self._size = size
        self.names: list[str] = []
        self.open = 0
        self.most = 0
        self._ready = ready

    def __call__(self, path: Path) -> Gtk.MediaStream:
        stream = Stream(*self._size)
        self.names.append(path.name)
        self.open += 1
        self.most = max(self.most, self.open)
        stream.weak_ref(self._closed)
        ready = self._ready(path)

        def read() -> bool:
            if ready:
                stream.stream_prepared(False, True, False, 1_000_000)
            else:
                stream.gerror(
                    GLib.Error.new_literal(
                        Gio.io_error_quark(), "no decoder", Gio.IOErrorEnum.FAILED
                    )
                )
            return False

        GLib.timeout_add(30, read)
        return stream

    def _closed(self) -> None:
        self.open -= 1


def shown(folder: Path, videos: Videos, *names: str) -> tuple[Gtk.Window, Gtk.Box]:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    for name in names:
        (folder / name).write_bytes(b"webm")
        box.append(VideoFace(folder / name, name, videos))
    window = Gtk.Window(child=box)
    window.present()
    return window, box


def stills(root: Gtk.Widget) -> list[Gdk.Texture]:
    return [
        paintable
        for w in widgets(root)
        if isinstance(w, Gtk.Picture)
        and isinstance(paintable := w.get_paintable(), Gdk.Texture)
    ]


def test_videos_show_a_frame_each_and_are_opened_one_at_a_time(tmp_path: Path) -> None:
    opened = Opened()
    window, box = shown(tmp_path, Videos(StillReader(opened)), "a", "b", "c")

    assert settle(lambda: len(stills(box)) == 3 and opened.open == 0)
    assert opened.most == 1
    # The newest is at the bottom, where the Conversation opens.
    assert opened.names == ["c", "b", "a"]
    assert {(s.get_width(), s.get_height()) for s in stills(box)} == {(640, 320)}
    window.destroy()


def test_a_video_that_cannot_be_read_does_not_hold_up_the_next(tmp_path: Path) -> None:
    opened = Opened(ready=lambda path: path.name != "bad")
    window, box = shown(tmp_path, Videos(StillReader(opened)), "good", "bad")

    assert settle(lambda: len(stills(box)) == 1 and opened.open == 0)
    assert opened.names == ["bad", "good"]
    window.destroy()


def test_a_video_drawn_again_is_not_read_again(tmp_path: Path) -> None:
    """Switching between two Conversations draws their videos each time."""
    opened = Opened()
    videos = Videos(StillReader(opened))
    window, box = shown(tmp_path, videos, "a")
    assert settle(lambda: len(stills(box)) == 1)
    window.destroy()

    window, box = shown(tmp_path, videos, "other")
    box.append(VideoFace(tmp_path / "a", "a", videos))

    assert settle(lambda: len(stills(box)) == 2)
    assert opened.names == ["a", "other"]
    window.destroy()


def test_a_video_no_longer_shown_is_not_read(tmp_path: Path) -> None:
    opened = Opened()
    window, _box = shown(tmp_path, Videos(StillReader(opened)), "a", "b", "c")
    window.destroy()

    settle(lambda: opened.open == 0)
    assert len(opened.names) <= 1


def test_a_video_held_upright_has_an_upright_still(tmp_path: Path) -> None:
    """Review of #225: the frame itself does not know how it is turned."""
    opened = Opened(size=(640, 1280))
    window, box = shown(tmp_path, Videos(StillReader(opened)), "a")

    assert settle(lambda: len(stills(box)) == 1)
    (still,) = stills(box)
    assert (still.get_width(), still.get_height()) == (160, 320)
    window.destroy()


def test_a_video_put_back_many_times_is_read_once(tmp_path: Path) -> None:
    """Review of #225: a turn takes a video off and puts it back as the answer
    around it grows, and each time asked for its still again."""
    opened = Opened(ready=lambda path: path.name != "bad")
    window, box = shown(tmp_path, Videos(StillReader(opened)), "good", "bad")

    for _ in range(5):
        for face in list(box):
            box.remove(face)
            box.append(face)
        settle(lambda: False, 0.1)

    assert len(stills(box)) == 1
    assert sorted(opened.names) == ["bad", "good"]
    window.destroy()


def test_a_video_closed_while_it_was_read_is_read_when_shown_again(
    tmp_path: Path,
) -> None:
    opened = Opened()
    videos = Videos(StillReader(opened))
    window, box = shown(tmp_path, videos, "a")
    assert settle(lambda: opened.open == 1 and not stills(box))
    face = box.get_first_child()
    box.remove(face)
    assert settle(lambda: opened.open == 0)

    box.append(face)

    assert settle(lambda: len(stills(box)) == 1)
    window.destroy()

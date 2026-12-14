"""The still frame a video shows until it is played."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk

from thoth.ui.pixbuf_texture import texture_of
from thoth.ui.still_reader import StillReader
from thoth.ui.video_face import VideoFace
from thoth.ui.videos import Videos

from .conftest import settle, widgets


class Stream(Gtk.MediaStream):
    """A video GStreamer has read the first frame of; CI has no decoders."""

    def do_get_current_image(self) -> Gdk.Paintable:
        frame = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1280, 640)
        return texture_of(frame)


class Opened:
    """Opens streams, and counts those open now and the most ever at once."""

    def __init__(self, ready: Callable[[Path], bool] = lambda _path: True) -> None:
        self.names: list[str] = []
        self.open = 0
        self.most = 0
        self._ready = ready

    def __call__(self, path: Path) -> Gtk.MediaStream:
        stream = Stream()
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

        GLib.idle_add(read)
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

"""The first frame of each video, read from one open video at a time."""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from gi.repository import Gdk, GLib, Graphene, Gtk

#: The largest a still is kept, as wide and as high as the drawer shows one.
_WIDEST, _HIGHEST = 820, 320
#: How long a video may take to give a frame before the next is read.
_PATIENCE = 5
#: Stills kept to draw again, about half a megabyte each.
_MOST_KEPT = 100
_FORMAT = Gdk.MemoryFormat.R8G8B8

type _Version = tuple[Path, int, int]


class WantsStill(Protocol):
    path: Path

    def get_mapped(self) -> bool: ...

    def get_native(self) -> Gtk.Native | None: ...

    def show_still(self, still: Gdk.Texture) -> None: ...


@dataclass
class _Reading:
    video: WantsStill
    stream: Gtk.MediaStream
    handlers: list[int] = field(default_factory=list)
    timer: int = 0


def _opened(path: Path) -> Gtk.MediaStream:
    return Gtk.MediaFile.new_for_filename(str(path))


class StillReader:
    def __init__(self, opened: Callable[[Path], Gtk.MediaStream] = _opened) -> None:
        self._opened = opened
        self._waiting: list[WantsStill] = []
        self._reading: _Reading | None = None
        self._kept: dict[_Version, Gdk.Texture] = {}

    def want(self, video: WantsStill) -> None:
        version = _version(video.path)
        if version is None:
            return
        if (kept := self._kept.get(version)) is not None:
            video.show_still(kept)
            return
        self._waiting.append(video)
        if len(self._waiting) == 1:
            GLib.idle_add(self._next)

    def _next(self) -> bool:
        # From the end: the newest is at the bottom, where the person looks.
        while self._reading is None and self._waiting:
            video = self._waiting.pop()
            if video.get_mapped():
                self._read(video)
        return False

    def _read(self, video: WantsStill) -> None:
        stream = self._opened(video.path)
        self._reading = reading = _Reading(video, stream)
        reading.handlers = [
            stream.connect(signal, self._look)
            for signal in ("notify::prepared", "notify::error", "invalidate-contents")
        ]
        reading.timer = GLib.timeout_add_seconds(_PATIENCE, self._give_up)
        self._look()

    def _look(self, *_args: object) -> None:
        if self._reading is None:
            return
        stream = self._reading.stream
        if stream.get_error() is not None:
            self._close()
        elif stream.is_prepared() and isinstance(
            # Prepared comes before the first frame, which is a texture.
            stream.get_current_image(),
            Gdk.Texture,
        ):
            self._show(self._reading.video, stream)
            self._close()

    def _show(self, video: WantsStill, stream: Gtk.MediaStream) -> None:
        still = _still(stream, video.get_native())
        version = _version(video.path)
        if still is None:
            return
        if version is not None:
            if len(self._kept) >= _MOST_KEPT:
                del self._kept[next(iter(self._kept))]
            self._kept[version] = still
        video.show_still(still)

    def _give_up(self) -> bool:
        if self._reading is not None:
            self._reading.timer = 0
            self._close()
        return False

    def _close(self) -> None:
        reading, self._reading = self._reading, None
        if reading is None:
            return
        for handler in reading.handlers:
            reading.stream.disconnect(handler)
        if reading.timer:
            GLib.source_remove(reading.timer)
        # Later, as GTK still holds the stream while it reports its frame.
        GLib.idle_add(self._next)


def _version(path: Path) -> _Version | None:
    """The file as it is now, so a video made again is read again."""
    try:
        found = path.stat()
    except OSError:
        return None
    return path, found.st_mtime_ns, found.st_size


def _still(stream: Gtk.MediaStream, native: Gtk.Native | None) -> Gdk.Texture | None:
    """The frame as it is shown, turned as the video says, copied to memory so
    that it keeps no buffer of the video's open."""
    renderer = native.get_renderer() if native is not None else None
    width, height = stream.get_intrinsic_width(), stream.get_intrinsic_height()
    if renderer is None or width <= 0 or height <= 0:
        return None
    scale = min(_WIDEST / width, _HIGHEST / height, 1)
    width, height = max(1, round(width * scale)), max(1, round(height * scale))
    snapshot = Gtk.Snapshot()
    stream.snapshot(snapshot, width, height)
    node = snapshot.to_node()
    if node is None:
        return None
    area = Graphene.Rect().init(0, 0, width, height)
    downloader = Gdk.TextureDownloader.new(renderer.render_texture(node, area))
    downloader.set_format(_FORMAT)
    pixels, stride = downloader.download_bytes()
    return Gdk.MemoryTexture.new(width, height, _FORMAT, pixels, stride)

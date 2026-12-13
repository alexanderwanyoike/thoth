"""Videos in the composer and the Conversation (card 6 of "Images and videos
in Conversations")."""

from __future__ import annotations

from pathlib import Path

from gi.repository import Gtk

from thoth.engine import Attachment

from .conftest import texts, widgets
from .test_question_pictures import asked
from .test_turn_view import drawn


class Prepared(Gtk.MediaStream):
    """A stream that knows its length at once, as GStreamer's does once it
    has read the file; CI has no decoders."""

    def __init__(self, seconds: int) -> None:
        super().__init__()
        self.stream_prepared(True, True, True, seconds * 1_000_000)


def video(folder: Path, name: str = "recording.webm") -> Attachment:
    path = folder / name
    path.write_bytes(b"webm")
    return Attachment(f"id-{name}", "video/webm", name, path, 4)


def test_a_video_tile_shows_its_length_and_a_play_mark(
    tmp_path: Path, monkeypatch
) -> None:
    from thoth.ui import attachment_tile
    from thoth.ui.attachment_tile import AttachmentTile

    monkeypatch.setattr(attachment_tile, "_stream", lambda _path: Prepared(83))

    tile = AttachmentTile(video(tmp_path))

    assert "1:23" in texts(tile)
    marks = [w for w in widgets(tile) if isinstance(w, Gtk.Image)]
    assert any(m.get_icon_name() == "media-playback-start-symbolic" for m in marks)
    assert any(isinstance(w, Gtk.Picture) for w in widgets(tile))


def test_a_video_in_the_conversation_is_a_player_that_waits_for_a_click(
    tmp_path: Path,
) -> None:
    view = drawn(asked(video(tmp_path)))

    players = [w for w in widgets(view) if isinstance(w, Gtk.Video)]
    assert len(players) == 1
    assert not players[0].get_autoplay()
    assert players[0].get_file().get_path() == str(tmp_path / "recording.webm")


def test_a_video_no_longer_kept_draws_a_tile_that_says_so(tmp_path: Path) -> None:
    gone = Attachment("a1", "video/webm", "recording.webm", tmp_path / "gone", 4)

    view = drawn(asked(gone))

    assert [w for w in widgets(view) if isinstance(w, Gtk.Video)] == []
    assert "No longer kept" in texts(view)


def test_a_video_in_the_conversation_is_never_wider_than_360(tmp_path: Path) -> None:
    """A recording is 1280 wide or more; the turn must not grow to it."""
    from gi.repository import Adw

    view = drawn(asked(video(tmp_path)))

    player = next(w for w in widgets(view) if isinstance(w, Gtk.Video))
    clamp = player.get_parent()
    assert isinstance(clamp, Adw.Clamp)
    assert clamp.get_maximum_size() == 360


def test_a_length_from_an_hour_shows_its_hours() -> None:
    from thoth.ui.attachment_tile import length_of

    assert length_of(3_723_000_000) == "1:02:03"
    assert length_of(83_000_000) == "1:23"


def test_a_video_tile_reads_the_video_itself(tmp_path: Path) -> None:
    from thoth.ui.attachment_tile import _stream

    clip = video(tmp_path)

    assert _stream(clip.path).get_file().get_path() == str(clip.path)


def test_a_frame_is_drawn_to_fill_the_square_and_cropped() -> None:
    """A 1280 by 720 frame drawn in a 64 square: scaled to 64 high, centred,
    and cut at the square's edges."""
    from gi.repository import Gdk, GdkPixbuf, GLib

    from thoth.ui.cover_paintable import CoverPaintable

    wide = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 1280, 720)
    wide.fill(0x3366CCFF)
    frame = Gdk.MemoryTexture.new(
        1280,
        720,
        Gdk.MemoryFormat.R8G8B8,
        GLib.Bytes.new(wide.get_pixels()),
        wide.get_rowstride(),
    )
    cover = CoverPaintable(frame, 64)
    snapshot = Gtk.Snapshot()

    cover.snapshot(snapshot, 64, 64)
    bounds = snapshot.to_node().get_bounds()

    assert (cover.get_intrinsic_width(), cover.get_intrinsic_height()) == (64, 64)
    assert bounds.get_width() == 64
    assert bounds.get_height() == 64
    assert bounds.get_x() == 0


def test_a_new_frame_redraws_the_square() -> None:
    from thoth.ui.cover_paintable import CoverPaintable

    stream = Prepared(10)
    cover = CoverPaintable(stream, 64)
    redrawn = []
    cover.connect("invalidate-contents", lambda _p: redrawn.append(True))

    stream.invalidate_contents()

    assert redrawn == [True]


def test_a_link_in_place_of_a_kept_video_says_no_longer_kept(tmp_path: Path) -> None:
    """Review of #195: the tile followed the link and showed a video icon."""
    clip = video(tmp_path)
    link = tmp_path / "v1"
    link.symlink_to(clip.path)

    view = drawn(asked(Attachment("v1", "video/webm", "recording.webm", link, 4)))

    assert [w for w in widgets(view) if isinstance(w, Gtk.Video)] == []
    assert "No longer kept" in texts(view)


class Playing(Prepared):
    """A stream that plays when told, as GStreamer's does."""

    def do_play(self) -> bool:
        return True


def test_a_video_stops_when_the_drawer_is_put_away(tmp_path: Path) -> None:
    """Review of #195: Gtk.Video does not pause when it is no longer shown,
    so its sound went on with the drawer away."""
    view = drawn(asked(video(tmp_path)))
    window = Gtk.Window(child=view)
    window.present()
    player = next(w for w in widgets(view) if isinstance(w, Gtk.Video))
    stream = Playing(83)
    player.set_media_stream(stream)
    stream.play()

    window.set_visible(False)

    assert not stream.get_playing()


def test_a_removed_video_tile_lets_its_video_go_at_once() -> None:
    """Review of #195: two reference cycles kept the stream, its open file
    and its GStreamer threads until Python's cycle collector ran."""
    import gc

    from thoth.ui.attachment_tile import _video_face

    gone: list[bool] = []
    gc.disable()
    try:
        stream = Prepared(83)
        stream.weak_ref(lambda: gone.append(True))
        face = _video_face(stream)
        del stream, face
        assert gone == [True]
    finally:
        gc.enable()


def test_a_video_that_cannot_be_read_shows_no_length(
    tmp_path: Path, monkeypatch
) -> None:
    """Review of #195: GStreamer reports a video it cannot read as prepared
    with no length, and the tile said 0:00."""
    from thoth.ui import attachment_tile
    from thoth.ui.attachment_tile import AttachmentTile

    monkeypatch.setattr(attachment_tile, "_stream", lambda _path: Prepared(0))

    tile = AttachmentTile(video(tmp_path))

    assert "0:00" not in texts(tile)


def test_a_wide_frame_is_centred_in_its_square() -> None:
    """Review of #195: the bounds test passed with no centring at all. A
    frame red on its outer quarters and blue in its middle half shows only
    blue in the square once centred."""
    from gi.repository import Gdk, GLib, Graphene, Gsk

    from thoth.ui.cover_paintable import CoverPaintable

    width, height = 128, 64
    row = b"".join(
        b"\x00\x00\xff" if width // 4 <= x < 3 * width // 4 else b"\xff\x00\x00"
        for x in range(width)
    )
    frame = Gdk.MemoryTexture.new(
        width, height, Gdk.MemoryFormat.R8G8B8, GLib.Bytes.new(row * height), width * 3
    )
    snapshot = Gtk.Snapshot()
    CoverPaintable(frame, 64).snapshot(snapshot, 64, 64)
    renderer = Gsk.CairoRenderer()
    renderer.realize_for_display(Gdk.Display.get_default())
    drawn_square = renderer.render_texture(
        snapshot.to_node(), Graphene.Rect().init(0, 0, 64, 64)
    )
    renderer.unrealize()
    downloader = Gdk.TextureDownloader.new(drawn_square)
    downloader.set_format(Gdk.MemoryFormat.R8G8B8)
    pixels, stride = downloader.download_bytes()
    data = pixels.get_data()

    seen = [
        tuple(data[32 * stride + x * 3 : 32 * stride + x * 3 + 3]) for x in (2, 32, 61)
    ]
    assert seen == [(0, 0, 255)] * 3


def test_a_new_frame_redraws_a_tile_only_gtk_holds() -> None:
    """Review of #195, round 2: the cover's Python half died once only GTK
    held it, so the tile never drew the video's first frame."""
    import gc

    from thoth.ui.attachment_tile import _video_face

    stream = Prepared(10)
    window = Gtk.Window(child=_video_face(stream))
    gc.collect()
    picture = next(w for w in widgets(window.get_child()) if isinstance(w, Gtk.Picture))
    redrawn: list[bool] = []
    picture.get_paintable().connect(
        "invalidate-contents", lambda _p: redrawn.append(True)
    )

    stream.invalidate_contents()

    assert redrawn == [True]
    window.destroy()

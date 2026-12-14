"""Videos in the composer and the Conversation (card 6 of "Images and videos
in Conversations")."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import cast

from gi.repository import Gdk, Gtk

from thoth.engine import Attachment
from thoth.ui.turn_view import TurnView

from .conftest import settle, texts, widgets
from .test_question_pictures import asked, picture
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


def players(root: Gtk.Widget) -> list[Gtk.Video]:
    return [w for w in widgets(root) if isinstance(w, Gtk.Video)]


def play(root: Gtk.Widget, which: int = 0) -> Gtk.Video:
    """Press play on a video of those waiting under ``root``; its player. The
    name after Play tells its button from the one in GTK's own controls."""
    buttons = [
        w
        for w in widgets(root)
        if isinstance(w, Gtk.Button)
        and w.get_visible()
        and (w.get_tooltip_text() or "").startswith("Play ")
    ]
    had = players(root)
    buttons[which].emit("clicked")
    return next(w for w in players(root) if w not in had)


def test_a_video_in_the_conversation_opens_no_player_until_it_is_played(
    tmp_path: Path,
) -> None:
    """A player holds about 23 open files and 22 threads. With one for every
    video drawn, a Conversation of 55 took the window to its limit of 1024."""
    view = drawn(asked(video(tmp_path)))
    Gtk.Window(child=view).present()
    assert players(view) == []

    player = play(view)

    assert player.get_media_stream().get_playing()
    assert player.get_file().get_path() == str(tmp_path / "recording.webm")


def test_playing_a_video_closes_the_one_played_before(tmp_path: Path) -> None:
    """Else playing one after another opens as many players as drawing them
    all did."""
    from .test_drawer import drawer

    window, _ = drawer()
    turn = window.app.conversation.asked("look")
    turn.attachments = (video(tmp_path, "asked.webm"),)
    video(tmp_path, "shown.webm")
    turn.answer = f"![shown]({tmp_path / 'shown.webm'})"
    window.refresh()
    first = play(window.transcript)

    second = play(window.transcript)

    assert second.get_file().get_path() != first.get_file().get_path()
    assert players(window.transcript) == [second]


def test_a_video_no_longer_kept_draws_a_tile_that_says_so(tmp_path: Path) -> None:
    gone = Attachment("a1", "video/webm", "recording.webm", tmp_path / "gone", 4)

    view = drawn(asked(gone))

    assert [w for w in widgets(view) if isinstance(w, Gtk.Video)] == []
    assert "No longer kept" in texts(view)


def test_a_video_in_the_conversation_is_never_wider_than_360(tmp_path: Path) -> None:
    """A recording is 1280 wide or more; the turn must not grow to it."""
    from gi.repository import Adw

    view = drawn(asked(video(tmp_path)))

    clamp = play(view).get_ancestor(Adw.Clamp)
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


def test_a_video_stops_when_it_is_no_longer_shown(tmp_path: Path) -> None:
    """Review of #195: Gtk.Video does not pause when it is no longer shown,
    as on a switch to another page. Putting the drawer away is tested with
    the drawer, which is never hidden."""
    view = drawn(asked(video(tmp_path)))
    window = Gtk.Window(child=view)
    window.present()
    player = play(view)
    stream = Playing(83)
    player.set_media_stream(stream)
    stream.play()

    window.set_visible(False)

    assert settle(lambda: not stream.get_playing())


def drawn_again(tmp_path: Path) -> tuple[Gtk.MediaStream, Callable[[], None]]:
    """A video being played, and what draws it again as a word does that comes
    after it in a list: the turn takes its widget off and puts it back."""
    view = drawn(asked(video(tmp_path)))
    box = Gtk.Box()
    box.append(view)
    window = Gtk.Window(child=box)
    window.present()
    player = play(view)
    stream = Playing(83)
    player.set_media_stream(stream)
    stream.play()

    def again() -> None:
        box.remove(view)
        box.append(view)
        settle(lambda: False, 0.1)

    return stream, again


def test_a_video_plays_on_while_the_answer_around_it_grows(tmp_path: Path) -> None:
    stream, again = drawn_again(tmp_path)

    again()

    assert stream.get_playing()


def test_a_paused_video_stays_paused_when_drawn_again(tmp_path: Path) -> None:
    """Review of #225: Gtk.Video with autoplay plays each time it is mapped."""
    stream, again = drawn_again(tmp_path)
    stream.pause()

    again()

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


def _lets_its_video_go(
    *attachments: Attachment, before: Callable[[TurnView], None] = lambda _view: None
) -> bool:
    """Whether a video goes once the Conversation it was asked in closes."""
    from .test_drawer import drawer

    window, _ = drawer()
    window.app.conversation.asked("look", attachments=attachments)
    window.refresh()
    before(window.transcript.views[0])
    gone: list[bool] = []
    player = play(window.transcript)
    player.weak_ref(lambda: gone.append(True))
    del player
    window.clear()
    return settle(lambda: gone == [True])


def test_a_closed_conversation_lets_its_videos_go(tmp_path: Path) -> None:
    """Each video holds about 17 open files. Turns that were never let go
    took the window past its 1024 after a few Conversations, and GLib aborts
    when it can open no more."""
    assert _lets_its_video_go(video(tmp_path))


def test_a_picture_beside_a_video_does_not_keep_it(tmp_path: Path) -> None:
    """Review of #213: the picture's button held what holds them both."""
    assert _lets_its_video_go(picture(tmp_path, "shot.png"), video(tmp_path))


def test_a_picture_opened_whole_does_not_keep_the_video_beside_it(
    tmp_path: Path,
) -> None:
    """Review of #213: the closed viewer stayed, and held what opened it."""

    def look(view: TurnView) -> None:
        opener = next(
            w
            for w in widgets(view.pictures)
            if isinstance(w, Gtk.Button) and w.has_css_class("harness-question-picture")
        )
        opener.emit("clicked")
        assert view.pictures.viewer is not None
        view.pictures.viewer.close_on_key(Gdk.KEY_Escape)

    shot = picture(tmp_path, "shot.png")
    assert _lets_its_video_go(shot, video(tmp_path), before=look)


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


def test_a_new_frame_redraws_a_tile_only_gtk_holds() -> None:
    """Review of #195, round 2: a paintable of our own lost its Python half
    once only GTK held it, so the tile never drew the video's first frame."""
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


class Wide(Prepared):
    """A 1280 by 720 frame, blue in its middle 60% and red outside it. Its
    middle square is the middle 56%, so a centred square crop shows only
    blue, and one from the left shows red."""

    def do_get_intrinsic_width(self) -> int:
        return 1280

    def do_get_intrinsic_height(self) -> int:
        return 720

    def do_snapshot(self, snapshot: Gdk.Snapshot, width: float, height: float) -> None:
        from gi.repository import Graphene

        drawing = cast(Gtk.Snapshot, snapshot)
        red, blue = Gdk.RGBA(), Gdk.RGBA()
        red.parse("red")
        blue.parse("blue")
        drawing.append_color(red, Graphene.Rect().init(0, 0, width, height))
        drawing.append_color(
            blue, Graphene.Rect().init(width * 0.2, 0, width * 0.6, height)
        )


def test_a_video_tile_is_a_64_pixel_centred_crop_of_its_frame(
    tmp_path: Path, monkeypatch
) -> None:
    """Review of #195, round 3: written after the code. Without the clamps the
    tile grew to the video's size; with another fit the frame was squashed."""
    from gi.repository import Graphene, Gsk

    from thoth.ui import attachment_tile
    from thoth.ui.attachment_tile import AttachmentTile

    monkeypatch.setattr(attachment_tile, "_stream", lambda _path: Wide(10))
    box = Gtk.Box(halign=Gtk.Align.START, valign=Gtk.Align.START)
    box.append(AttachmentTile(video(tmp_path)))
    window = Gtk.Window(default_width=400, default_height=300, child=box)
    window.present()
    tile = box.get_first_child()
    settle(lambda: tile.get_width() > 0)
    frame = next(w for w in widgets(tile) if isinstance(w, Gtk.Picture))

    snapshot = Gtk.Snapshot()
    Gtk.WidgetPaintable.new(frame).snapshot(snapshot, 64, 64)
    renderer = Gsk.CairoRenderer()
    renderer.realize_for_display(Gdk.Display.get_default())
    drawn = renderer.render_texture(
        snapshot.to_node(), Graphene.Rect().init(0, 0, 64, 64)
    )
    renderer.unrealize()
    downloader = Gdk.TextureDownloader.new(drawn)
    downloader.set_format(Gdk.MemoryFormat.R8G8B8)
    pixels, stride = downloader.download_bytes()
    data = pixels.get_data()
    window.destroy()

    assert (tile.get_width(), tile.get_height()) == (64, 64)
    assert [
        tuple(data[32 * stride + x * 3 : 32 * stride + x * 3 + 3]) for x in (2, 32, 61)
    ] == [(0, 0, 255)] * 3


def test_the_keys_stay_with_a_video_played_from_the_keyboard(tmp_path: Path) -> None:
    """Review of #225: the play button went with the focus on it."""
    view = drawn(asked(video(tmp_path)))
    window = Gtk.Window(child=view)
    window.present()
    next(
        w
        for w in widgets(view)
        if isinstance(w, Gtk.Button) and w.get_tooltip_text() == "Play recording.webm"
    ).grab_focus()

    player = play(view)

    assert window.get_focus() is player


def test_space_pauses_the_video_and_plays_it_again(tmp_path: Path) -> None:
    """Review of #225: the player's controls show only for the pointer, so a
    video played from the keyboard could not be paused from it."""
    view = drawn(asked(video(tmp_path)))
    window = Gtk.Window(child=view)
    window.present()
    player = play(view)
    stream = Playing(83)
    player.set_media_stream(stream)
    stream.play()
    keys = next(
        c for c in player.observe_controllers() if isinstance(c, Gtk.EventControllerKey)
    )

    def press(key: int) -> bool:
        return keys.emit("key-pressed", key, 0, Gdk.ModifierType(0))

    assert press(Gdk.KEY_space)
    assert not stream.get_playing()
    assert press(Gdk.KEY_Return)
    assert stream.get_playing()
    assert not press(Gdk.KEY_Escape)
    window.destroy()

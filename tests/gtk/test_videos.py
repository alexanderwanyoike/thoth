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

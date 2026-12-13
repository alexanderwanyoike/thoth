"""Each block of an answer is drawn by its own widget, with the classes the
Skin styles; what the blocks are is decided in thoth/markdown."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import pytest
from gi.repository import Gtk

from thoth.markdown import (
    Code,
    Embed,
    Heading,
    ListBlock,
    ListItem,
    Paragraph,
    Quote,
    Rule,
    Table,
)
from thoth.ui.code_view import COPIED_MS, CodeView
from thoth.ui.markdown_blocks import block_widget

from .conftest import PNG_1X1, settle, texts, widgets

HOME = Path("/home/tester")


def test_a_heading_says_its_level() -> None:
    label = block_widget(Heading(2, "Timer"), None, HOME)

    assert label.get_text() == "Timer"
    assert label.has_css_class("harness-heading")
    assert label.has_css_class("level-2")


def test_a_quote_and_a_paragraph_carry_their_own_classes() -> None:
    quote, paragraph = (
        block_widget(Quote("as said"), None, HOME),
        block_widget(Paragraph("plain"), None, HOME),
    )

    assert (quote.get_text(), quote.has_css_class("harness-quote")) == ("as said", True)
    assert (paragraph.get_text(), paragraph.has_css_class("harness-paragraph")) == (
        "plain",
        True,
    )


def test_a_list_shows_each_items_marker_and_text_indented_by_depth() -> None:
    block = ListBlock((ListItem(0, "-", "first"), ListItem(1, "1.", "inner")))

    widget = block_widget(block, None, HOME)

    assert texts(widget) == ["-", "first", "1.", "inner"]
    rows = [row for row in widgets(widget) if row.get_parent() is widget]
    assert [row.get_margin_start() for row in rows] == [0, 18]


def test_a_table_puts_its_header_above_its_rows() -> None:
    widget = block_widget(Table(("Key", "Does"), (("Space", "Pause"),)), None, HOME)

    assert isinstance(widget, Gtk.Grid)
    header, cell = widget.get_child_at(1, 0), widget.get_child_at(0, 1)
    assert (header.get_text(), header.has_css_class("harness-table-header")) == (
        "Does",
        True,
    )
    assert (cell.get_text(), cell.has_css_class("harness-table-cell")) == (
        "Space",
        True,
    )


def test_a_rule_is_a_line_the_skin_draws() -> None:
    assert block_widget(Rule(), None, HOME).has_css_class("harness-rule")


def test_markup_that_does_not_parse_is_shown_as_plain_text() -> None:
    label = block_widget(Paragraph("<b>unclosed"), None, HOME)

    assert label.get_text() == "<b>unclosed"


def test_a_code_block_names_its_language_and_holds_its_source() -> None:
    widget = block_widget(Code("python", "print(1)\n"), None, HOME)

    assert isinstance(widget, CodeView)
    assert "python" in texts(widget)
    buffer = widget.buffer
    start, end = buffer.get_bounds()
    assert buffer.get_text(start, end, False) == "print(1)\n"
    assert buffer.get_language().get_id() == "python3"


def test_a_code_block_with_no_language_is_called_code() -> None:
    widget = block_widget(Code(None, "x\n"), None, HOME)

    assert "code" in texts(widget)
    assert widget.buffer.get_language() is None


def test_copying_a_code_block_puts_its_source_on_the_clipboard() -> None:
    widget = CodeView(Code("sh", "ls -l\n"), None)
    copy = next(w for w in widgets(widget) if isinstance(w, Gtk.Button))
    copied: list[str] = []

    copy.emit("clicked")
    clipboard = widget.get_clipboard()
    clipboard.read_text_async(
        None, lambda board, result: copied.append(board.read_text_finish(result))
    )

    assert copy.get_label() == "Copied"
    assert settle(lambda: copied == ["ls -l\n"])


def test_a_copied_code_block_offers_to_copy_again_after_a_moment() -> None:
    widget = CodeView(Code("sh", "ls -l\n"), None)
    copy = next(w for w in widgets(widget) if isinstance(w, Gtk.Button))

    copy.emit("clicked")
    assert copy.get_label() == "Copied"

    assert settle(lambda: copy.get_label() == "Copy", seconds=COPIED_MS / 1000 + 1)


def test_a_block_osiris_does_not_know_is_shown_as_its_text() -> None:
    label = block_widget("<b>odd</b>", None, HOME)

    assert label.get_text() == "<b>odd</b>"
    assert label.has_css_class("harness-paragraph")


def test_a_picture_in_an_answer_is_drawn_from_its_file(tmp_path) -> None:
    (tmp_path / "shot.png").write_bytes(PNG_1X1)

    widget = block_widget(Embed("shot.png", "a shot", "image"), None, tmp_path)

    picture = next(w for w in [widget, *widgets(widget)] if isinstance(w, Gtk.Picture))
    paintable = picture.get_paintable()
    assert (paintable.get_intrinsic_width(), paintable.get_intrinsic_height()) == (1, 1)
    assert picture.get_alternative_text() == "a shot"
    assert widget.has_css_class("harness-embed")


def test_a_video_in_an_answer_can_be_played(tmp_path) -> None:
    (tmp_path / "demo.webm").write_bytes(b"\x1a\x45\xdf\xa3")

    widget = block_widget(Embed("demo.webm", "the demo", "video"), None, tmp_path)

    video = next(w for w in [widget, *widgets(widget)] if isinstance(w, Gtk.Video))
    assert video.get_file().get_path() == str(tmp_path / "demo.webm")
    assert not video.get_autoplay()


def test_a_picture_whose_file_is_missing_says_so(tmp_path) -> None:
    widget = block_widget(Embed("gone.png", "a shot", "image"), None, tmp_path)

    assert texts(widget) == ["Picture not found: gone.png"]
    assert widget.has_css_class("harness-embed-note")


def _chunk(kind: bytes, data: bytes) -> bytes:
    crc = struct.pack(">I", zlib.crc32(kind + data))
    return struct.pack(">I", len(data)) + kind + data + crc


def black_and_white_png(width: int, height: int) -> bytes:
    """A real PNG of one bit a pixel, all black: large in pixels, small on
    disk."""
    header = struct.pack(">IIBBBBB", width, height, 1, 0, 0, 0, 0)
    row = bytes(1 + (width + 7) // 8)
    packer = zlib.compressobj()
    data = b"".join(packer.compress(row) for _ in range(height)) + packer.flush()
    return (
        PNG_1X1[:8]
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", data)
        + _chunk(b"IEND", b"")
    )


def test_a_picture_too_large_to_decode_says_so(tmp_path) -> None:
    """A small file can claim a huge picture, which would take all memory."""
    (tmp_path / "huge.png").write_bytes(black_and_white_png(20000, 20000))

    widget = block_widget(Embed("huge.png", "a shot", "image"), None, tmp_path)

    assert texts(widget) == ["Picture too large to show: huge.png"]


def test_a_picture_that_cannot_be_read_says_so(tmp_path, monkeypatch) -> None:
    (tmp_path / "shot.png").write_bytes(PNG_1X1)
    # Mode 0 does not stop root, as CI's GTK job runs, so the check says no.
    monkeypatch.setattr("thoth.ui.answer_embed.os.access", lambda *_args: False)

    widget = block_widget(Embed("shot.png", "a shot", "image"), None, tmp_path)

    assert texts(widget) == ["Picture cannot be read: shot.png"]


@pytest.mark.parametrize(
    "content",
    (
        b"not a picture at all",
        # A whole PNG whose image data fails its checksum: its size reads,
        # the picture does not decode.
        bytes.fromhex(
            "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
            "1f15c4890000000d49444154789c6360f8cfc0f01f0005000201a3"
            "5ac3e30000000049454e44ae426082"
        ),
    ),
)
def test_a_picture_that_will_not_decode_says_so(tmp_path, content: bytes) -> None:
    (tmp_path / "shot.png").write_bytes(content)

    widget = block_widget(Embed("shot.png", "a shot", "image"), None, tmp_path)

    assert texts(widget) == ["Picture cannot be read: shot.png"]


def test_a_tall_narrow_picture_is_decoded_no_taller_than_shown(tmp_path) -> None:
    """Only the width was capped, so a strip of a picture was decoded whole."""
    (tmp_path / "strip.png").write_bytes(black_and_white_png(100, 20000))

    widget = block_widget(Embed("strip.png", "a strip", "image"), None, tmp_path)

    picture = next(w for w in [widget, *widgets(widget)] if isinstance(w, Gtk.Picture))
    assert picture.get_paintable().get_intrinsic_height() <= 1600


class Fetch:
    """Holds each address asked for until the test says what came back."""

    def __init__(self) -> None:
        self.asked: dict[str, object] = {}

    def __call__(self, address, done) -> None:
        self.asked[address] = done


WEB_SHOT = Embed("https://example.test/shot.png", "a shot", "image")


def test_a_picture_on_the_web_is_drawn_once_the_service_has_it(tmp_path) -> None:
    (tmp_path / "kept").write_bytes(PNG_1X1)
    fetch = Fetch()

    widget = block_widget(WEB_SHOT, None, tmp_path, fetch=fetch)
    assert texts(widget) == ["Loading picture: https://example.test/shot.png"]

    fetch.asked["https://example.test/shot.png"](tmp_path / "kept")
    (picture,) = [w for w in widgets(widget) if isinstance(w, Gtk.Picture)]
    assert picture.get_alternative_text() == "a shot"


def test_a_picture_the_service_could_not_fetch_says_why(tmp_path) -> None:
    fetch = Fetch()
    widget = block_widget(WEB_SHOT, None, tmp_path, fetch=fetch)

    fetch.asked["https://example.test/shot.png"]("HTTP 404: not found")

    assert texts(widget) == [
        "Picture could not be downloaded: https://example.test/shot.png"
        " (HTTP 404: not found)"
    ]


def test_a_picture_from_a_site_not_yet_allowed_asks_to_show_it(tmp_path) -> None:
    """Loaded with no click, an address the model was tricked into writing
    would send what it carries to that site."""
    from thoth.ui.answer_embed import SiteToAllow

    (tmp_path / "kept").write_bytes(PNG_1X1)
    fetch = Fetch()
    allowed: list[str] = []
    widget = block_widget(WEB_SHOT, None, tmp_path, fetch=fetch)
    done = fetch.asked["https://example.test/shot.png"]

    done(SiteToAllow("example.test", lambda: allowed.append("example.test")))
    assert texts(widget) == ["Show pictures from example.test?", "Show"]

    (show,) = [w for w in widgets(widget) if isinstance(w, Gtk.Button)]
    show.emit("clicked")
    assert allowed == ["example.test"]
    assert texts(widget) == ["Loading picture: https://example.test/shot.png"]

    done(tmp_path / "kept")
    assert [w for w in widgets(widget) if isinstance(w, Gtk.Picture)]

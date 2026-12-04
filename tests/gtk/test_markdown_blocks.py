"""Each block of an answer is drawn by its own widget, with the classes the
Skin styles; what the blocks are is decided in thoth/markdown.py."""

from __future__ import annotations

from gi.repository import Gtk

from thoth.markdown import (
    Code,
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

from .conftest import settle, texts, widgets


def test_a_heading_says_its_level() -> None:
    label = block_widget(Heading(2, "Timer"), None)

    assert label.get_text() == "Timer"
    assert label.has_css_class("harness-heading")
    assert label.has_css_class("level-2")


def test_a_quote_and_a_paragraph_carry_their_own_classes() -> None:
    quote, paragraph = (
        block_widget(Quote("as said"), None),
        block_widget(Paragraph("plain"), None),
    )

    assert (quote.get_text(), quote.has_css_class("harness-quote")) == ("as said", True)
    assert (paragraph.get_text(), paragraph.has_css_class("harness-paragraph")) == (
        "plain",
        True,
    )


def test_a_list_shows_each_items_marker_and_text_indented_by_depth() -> None:
    block = ListBlock((ListItem(0, "-", "first"), ListItem(1, "1.", "inner")))

    widget = block_widget(block, None)

    assert texts(widget) == ["-", "first", "1.", "inner"]
    rows = [row for row in widgets(widget) if row.get_parent() is widget]
    assert [row.get_margin_start() for row in rows] == [0, 18]


def test_a_table_puts_its_header_above_its_rows() -> None:
    widget = block_widget(Table(("Key", "Does"), (("Space", "Pause"),)), None)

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
    assert block_widget(Rule(), None).has_css_class("harness-rule")


def test_markup_that_does_not_parse_is_shown_as_plain_text() -> None:
    label = block_widget(Paragraph("<b>unclosed"), None)

    assert label.get_text() == "<b>unclosed"


def test_a_code_block_names_its_language_and_holds_its_source() -> None:
    widget = block_widget(Code("python", "print(1)\n"), None)

    assert isinstance(widget, CodeView)
    assert "python" in texts(widget)
    buffer = widget.buffer
    start, end = buffer.get_bounds()
    assert buffer.get_text(start, end, False) == "print(1)\n"
    assert buffer.get_language().get_id() == "python3"


def test_a_code_block_with_no_language_is_called_code() -> None:
    widget = block_widget(Code(None, "x\n"), None)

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
    label = block_widget("<b>odd</b>", None)

    assert label.get_text() == "<b>odd</b>"
    assert label.has_css_class("harness-paragraph")

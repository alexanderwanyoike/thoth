"""The widgets for an answer's markdown blocks.

What the blocks are, and how inline text becomes Pango markup, is decided in
thoth/markdown, where it is tested. These widgets only carry CSS classes;
how they look is the Skin's, in which colour the Theme's.
"""

import re
from pathlib import Path

from gi.repository import GLib, Gtk, GtkSource, Pango

from thoth.markdown import (
    Code,
    Embed,
    Heading,
    ListBlock,
    Paragraph,
    Quote,
    Rule,
    Table,
)
from thoth.ui.answer_embed import Fetch, embed_widget, no_fetch
from thoth.ui.code_view import CodeView
from thoth.ui.videos import Videos

_LINK_TAGS = re.compile(r'<a href="[^"]*">|</a>')


def _markup_label(markup: str, *classes: str) -> Gtk.Label:
    label = Gtk.Label(
        xalign=0,
        wrap=True,
        wrap_mode=Pango.WrapMode.WORD_CHAR,
        selectable=True,
        hexpand=True,
    )
    try:
        # The markup is built escaped, so this should never fail; if it does,
        # the text is shown plain rather than not at all. Links are GTK's
        # own extension to Pango markup, so they are left out of the check.
        Pango.parse_markup(_LINK_TAGS.sub("", markup), -1, "\0")
        label.set_markup(markup)
    except GLib.Error:
        label.set_text(markup)
    for name in classes:
        label.add_css_class(name)
    return label


def _list(block: ListBlock) -> Gtk.Widget:
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
    box.add_css_class("harness-list")
    for item in block.items:
        row = Gtk.Box(spacing=8, margin_start=item.depth * 18)
        marker = Gtk.Label(
            label=item.marker, xalign=1, valign=Gtk.Align.START, selectable=True
        )
        # The text's own class too, so the marker shares its line height.
        marker.add_css_class("harness-paragraph")
        marker.add_css_class("harness-list-marker")
        row.append(marker)
        row.append(_markup_label(item.markup, "harness-paragraph"))
        box.append(row)
    return box


def _table(block: Table) -> Gtk.Widget:
    grid = Gtk.Grid(column_homogeneous=False)
    grid.add_css_class("harness-table")
    for column, markup in enumerate(block.header):
        grid.attach(_markup_label(markup, "harness-table-header"), column, 0, 1, 1)
    for row, cells in enumerate(block.rows, start=1):
        for column, markup in enumerate(cells):
            grid.attach(_markup_label(markup, "harness-table-cell"), column, row, 1, 1)
    # Cells wrap rather than scroll: the drawer is narrow, and a table that
    # scrolls sideways hides half of every row.
    grid.set_valign(Gtk.Align.START)
    return grid


def _rule() -> Gtk.Widget:
    rule = Gtk.Box()
    rule.add_css_class("harness-rule")
    return rule


def block_widget(
    block: object,
    scheme: GtkSource.StyleScheme | None,
    folder: Path,
    fetch: Fetch = no_fetch,
    videos: Videos | None = None,
) -> Gtk.Widget:
    """A kind of block this window does not know yet is shown as its text."""
    widget: Gtk.Widget
    match block:
        case Heading():
            widget = _markup_label(
                block.markup, "harness-heading", f"level-{block.level}"
            )
        case Paragraph():
            widget = _markup_label(block.markup, "harness-paragraph")
        case Code():
            widget = CodeView(block, scheme)
        case ListBlock():
            widget = _list(block)
        case Quote():
            widget = _markup_label(block.markup, "harness-quote")
        case Table():
            widget = _table(block)
        case Rule():
            widget = _rule()
        case Embed():
            widget = embed_widget(block, folder, videos or Videos(), fetch)
        case _:
            widget = _markup_label(
                GLib.markup_escape_text(str(block)), "harness-paragraph"
            )
    return widget

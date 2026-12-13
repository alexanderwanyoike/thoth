"""A Skin may hide a sidebar row's controls until the pointer is on the row,
but never the buttons in the menu one of them opens."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from gi.repository import Gdk, Gtk

from thoth.ui.history_presenter import ConversationRow, SidebarView
from thoth.ui.sidebar import Sidebar
from thoth.ui.sidebar_actions import SidebarActions

from .conftest import widgets

SKINS = sorted(
    (Path(__file__).resolve().parents[2] / "apps" / "harness" / "skins").glob("*.css")
)
MARK = Gdk.RGBA()
MARK.parse("rgb(1,2,3)")


@pytest.mark.parametrize("skin", SKINS)
def test_conversations_indent_from_the_leading_edge_in_rtl(skin: Path) -> None:
    provider = Gtk.CssProvider()
    provider.load_from_path(str(skin))
    display = Gdk.Display.get_default()
    Gtk.StyleContext.add_provider_for_display(display, provider, 850)
    try:
        widget = Sidebar(
            SidebarActions(
                open_past=print,
                new=print,
                new_project=print,
                new_in=print,
                remove_project=print,
                archive=print,
                delete=print,
                fold=print,
            )
        )
        widget.show_history(SidebarView((), (ConversationRow("a", "Title"),)))
        row = next(r for r in widget.list if r.action == "a")
        row.box.set_direction(Gtk.TextDirection.RTL)
        row.allocate(260, 36, -1, None)
        left = row.box.translate_coordinates(row, 0, 0)[0]
        right = row.get_width() - left - row.box.get_width()
        assert right - left == 12
    finally:
        Gtk.StyleContext.remove_provider_for_display(display, provider)


@pytest.mark.parametrize("skin", SKINS)
def test_badge_overhangs_the_trailing_edge_in_rtl(skin: Path) -> None:
    from thoth.status import Status
    from thoth.ui.sidebar_mark import conversation_mark

    provider = Gtk.CssProvider()
    provider.load_from_path(str(skin))
    display = Gdk.Display.get_default()
    Gtk.StyleContext.add_provider_for_display(display, provider, 850)
    try:
        mark = conversation_mark("openai", Status.DONE)
        badge = mark.get_last_child()
        badge.set_direction(Gtk.TextDirection.RTL)
        mark.set_direction(Gtk.TextDirection.RTL)
        mark.allocate(16, 16, -1, None)
        assert badge.translate_coordinates(mark, 0, 0)[0] < 0
    finally:
        Gtk.StyleContext.remove_provider_for_display(display, provider)


def test_bubbles_selected_title_uses_the_theme_foreground() -> None:
    from .test_sidebar import THEME, sidebar

    provider = Gtk.CssProvider()
    provider.load_from_string(
        "@define-color harness_fg rgb(1,2,3);\n"
        "row:selected label { color: rgb(0,0,0); }\n"
        + (SKINS[0].parent / "bubbles.css").read_text()
    )
    display = Gdk.Display.get_default()
    Gtk.StyleContext.add_provider_for_display(display, provider, 850)
    try:
        widget, _ = sidebar(current=THEME.session)
        assert widget.list.get_selected_row().title.get_color().equal(MARK)
    finally:
        Gtk.StyleContext.remove_provider_for_display(display, provider)


def hiding(sheet: Path) -> list[str]:
    """The selectors of the Skin's rules that make something invisible."""
    rules = re.findall(
        r"([^{}]+)\{([^}]*)\}", re.sub(r"/\*.*?\*/", "", sheet.read_text(), flags=re.S)
    )
    return [
        selector.strip()
        for selectors, body in rules
        if re.search(r"opacity:\s*0\s*;", body)
        for selector in selectors.split(",")
    ]


def menu_buttons() -> list[Gtk.Button]:
    widget = Sidebar(
        SidebarActions(
            open_past=print,
            new=print,
            new_project=print,
            new_in=print,
            remove_project=print,
            archive=print,
            delete=print,
            fold=print,
        )
    )
    widget.show_history(
        SidebarView((), (ConversationRow("ses_a", "Make me a calm theme"),))
    )
    more = next(w for w in widgets(widget) if isinstance(w, Gtk.MenuButton))
    return [w for w in widgets(more.get_popover()) if isinstance(w, Gtk.Button)]


@pytest.mark.parametrize("sheet", SKINS, ids=lambda s: s.stem)
def test_no_skin_hides_the_buttons_of_a_conversations_menu(sheet: Path) -> None:
    buttons = menu_buttons()
    probe = Gtk.CssProvider()
    probe.load_from_string(
        "".join(f"{s} {{ color: rgb(1,2,3); }}\n" for s in hiding(sheet))
    )
    display = Gdk.Display.get_default()
    Gtk.StyleContext.add_provider_for_display(display, probe, 900)
    try:
        hidden = [b.get_label() for b in buttons if b.get_color().equal(MARK)]
    finally:
        Gtk.StyleContext.remove_provider_for_display(display, probe)
    assert hidden == []

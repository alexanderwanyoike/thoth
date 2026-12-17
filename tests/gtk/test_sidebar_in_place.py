"""Tests that Sidebar updates selection and unread markers in place."""

from __future__ import annotations

from pathlib import Path

from thoth.ui.history_presenter import ConversationRow, ProjectRow, SidebarView
from thoth.ui.sidebar import Sidebar
from thoth.ui.sidebar_actions import SidebarActions


def test_sidebar_updates_selection_and_unread_in_place_without_rebuilding() -> None:
    sidebar = Sidebar(
        SidebarActions(
            open_past=lambda _s: None,
            new=lambda: None,
            new_project=lambda: None,
            new_in=lambda _f: None,
            remove_project=lambda _f: None,
            archive=lambda _s: None,
            delete=lambda _s, _t: None,
            fold=lambda _f: None,
        )
    )
    folder = Path("/home/tester/Code/app")
    view1 = SidebarView(
        projects=(
            ProjectRow(
                "app",
                folder,
                (
                    ConversationRow("s1", "First", current=True, unread=False),
                    ConversationRow("s2", "Second", current=False, unread=True),
                ),
            ),
        ),
        loose=(),
    )
    view2 = SidebarView(
        projects=(
            ProjectRow(
                "app",
                folder,
                (
                    ConversationRow("s1", "First", current=False, unread=False),
                    ConversationRow("s2", "Second", current=True, unread=False),
                ),
            ),
        ),
        loose=(),
    )

    sidebar.show_history(view1)
    row_s2 = sidebar._by_session["s2"]
    assert row_s2.title.has_css_class("harness-unread")

    sidebar.show_history(view2)
    assert sidebar._by_session["s2"] is row_s2
    assert not row_s2.title.has_css_class("harness-unread")
    assert sidebar.list.get_selected_row() is row_s2

"""The Project button in a new Conversation's composer: where the
Conversation will run, chosen before the first message."""

from __future__ import annotations

from pathlib import Path

from tests.gtk.conftest import texts
from thoth.conversations import SavedProject, SavedProjects

from .test_drawer import drawer

TIMER = SavedProject("Timer", Path("/home/tester/Code/timer"), "2026-12-12T10:00Z")


def test_a_new_conversation_shows_the_project_button_reading_no_project() -> None:
    window, _ = drawer()

    window.refresh()

    button = window.composer.project_menu
    assert button.get_visible()
    assert "No project" in texts(button)
    assert window.composer.model_menu.get_next_sibling() is button


def test_the_menu_lists_the_saved_projects_and_new_project() -> None:
    window, _ = drawer()
    window.app.history.projects = SavedProjects((TIMER,))

    window.refresh()

    menu = window.composer.project_menu.get_popover()
    assert texts(menu) == ["No project", "Timer", "New project…"]

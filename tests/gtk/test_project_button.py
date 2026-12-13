"""The Project button in a new Conversation's composer: where the
Conversation will run, chosen before the first message."""

from __future__ import annotations

from tests.gtk.conftest import texts

from .test_drawer import drawer


def test_a_new_conversation_shows_the_project_button_reading_no_project() -> None:
    window, _ = drawer()

    window.refresh()

    button = window.composer.project_menu
    assert button.get_visible()
    assert "No project" in texts(button)
    assert window.composer.model_menu.get_next_sibling() is button

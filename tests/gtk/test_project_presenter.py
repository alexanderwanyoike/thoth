"""The Project button in a new Conversation's composer, decided without GTK."""

from __future__ import annotations

from pathlib import Path

from thoth.conversations import Conversation, SavedProject, SavedProjects
from thoth.ui.project_presenter import project_button

HOME = Path("/home/tester")
TIMER = SavedProject("Timer", HOME / "Code" / "timer", "2026-12-12T10:00:00Z")
THESIS = SavedProject("thesis", HOME / "Writing" / "thesis", "2026-12-11T10:00:00Z")


def test_the_menu_lists_no_project_then_the_saved_projects_by_name() -> None:
    button = project_button(SavedProjects((TIMER, THESIS)), Conversation())

    assert [(c.name, c.folder) for c in button.choices] == [
        ("No project", None),
        ("thesis", THESIS.folder),
        ("Timer", TIMER.folder),
    ]


def test_the_button_reads_no_project_or_the_projects_name() -> None:
    saved = SavedProjects((TIMER, THESIS))

    assert project_button(saved, Conversation()).face == "No project"
    assert project_button(saved, Conversation(folder=TIMER.folder)).face == "Timer"

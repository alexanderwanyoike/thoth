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


def test_a_folder_with_no_saved_project_is_named_by_the_folder() -> None:
    """The sidebar's + starts a Conversation in a Program's folder too."""
    folder = HOME / "Code" / "pomodoro"

    assert project_button(SavedProjects(), Conversation(folder=folder)).face == (
        "pomodoro"
    )


def test_the_button_shows_only_until_the_first_message() -> None:
    """A Conversation's folder is fixed once it starts."""
    started = Conversation()
    started.asked("Build a pomodoro timer")

    assert project_button(SavedProjects(), Conversation()).shown
    assert not project_button(SavedProjects(), started).shown
    assert not project_button(SavedProjects(), Conversation(session="ses_1")).shown

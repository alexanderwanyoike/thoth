"""The Projects a person creates are kept as data, with pure rules for
creating and removing one."""

from pathlib import Path

from thoth.conversations import SavedProject, SavedProjects

TIMER = Path("/home/tester/Code/timer")
MADE = "2026-12-12T10:00:00+00:00"


def test_a_created_project_is_kept_with_its_name_folder_and_time() -> None:
    assert SavedProjects().created("Timer", TIMER, MADE) == SavedProjects(
        (SavedProject("Timer", TIMER, MADE),)
    )


def test_a_blank_name_takes_the_folders_name() -> None:
    assert SavedProjects().created("  ", TIMER, MADE).projects == (
        SavedProject("timer", TIMER, MADE),
    )

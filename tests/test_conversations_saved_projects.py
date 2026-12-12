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


def test_creating_a_project_on_a_saved_folder_renames_that_entry() -> None:
    later = "2026-12-12T11:00:00+00:00"
    other = Path("/home/tester/Code/notes")
    saved = (
        SavedProjects()
        .created("Timer", TIMER, MADE)
        .created("Notes", other, MADE)
        .created("Clock", TIMER, later)
    )

    assert saved.projects == (
        SavedProject("Clock", TIMER, MADE),
        SavedProject("Notes", other, MADE),
    )


def test_removing_a_project_hides_its_folder_and_drops_its_entry() -> None:
    removed = SavedProjects().created("Timer", TIMER, MADE).removed(TIMER)

    assert removed == SavedProjects((), frozenset({TIMER}))


def test_creating_a_project_on_a_hidden_folder_shows_it_again() -> None:
    again = SavedProjects().removed(TIMER).created("Timer", TIMER, MADE)

    assert again == SavedProjects((SavedProject("Timer", TIMER, MADE),))


def test_one_folder_written_two_ways_is_one_saved_project() -> None:
    """Review of PR 151, round 2: the rule "one folder, one Project" belongs
    to the Projects themselves, not to whoever calls them."""
    other = TIMER.parent / "other" / ".." / "timer"
    saved = SavedProjects().created("Timer", other, MADE).created("Clock", TIMER, MADE)

    assert saved.projects == (SavedProject("Clock", TIMER, MADE),)
    assert saved.removed(other) == SavedProjects(hidden=frozenset({TIMER}))

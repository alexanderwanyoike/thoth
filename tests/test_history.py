"""Past Conversations as the sidebar shows them: grouped by Project, the most
recent first, with those that have no Project after."""

from __future__ import annotations

from pathlib import Path

from thoth.conversations import SavedProject, SavedProjects
from thoth.engine import Past
from thoth.history import Project, group, misplaced, project_program

HOME = Path("/home/tester")
POMODORO = HOME / "Code" / "pomodoro"
OSIRIS = HOME / "Code" / "osiris"
MADE = "2026-12-12T10:00:00+00:00"


def past(session: str, folder: Path, updated: float) -> Past:
    return Past(session, session.title(), folder, updated)


def test_conversations_in_a_projects_folder_are_grouped_under_it() -> None:
    timer = past("timer", POMODORO, 30)
    pause = past("pause", POMODORO, 20)
    theme = past("theme", HOME, 25)
    projects, loose = group([timer, theme, pause], HOME, SavedProjects())
    assert projects == [Project("pomodoro", POMODORO, [timer, pause])]
    assert loose == [theme]


def test_the_project_worked_in_most_recently_comes_first() -> None:
    old = past("old", OSIRIS, 10)
    new = past("new", POMODORO, 40)
    projects, _ = group([new, old], HOME, SavedProjects())
    assert [p.name for p in projects] == ["pomodoro", "osiris"]


def test_a_saved_project_shows_its_saved_name_over_its_folders() -> None:
    timer = past("timer", POMODORO, 30)
    saved = SavedProjects((SavedProject("Pomodoro timer", POMODORO, MADE),))
    projects, _ = group([timer], HOME, saved)
    assert projects == [Project("Pomodoro timer", POMODORO, [timer])]


def test_projects_with_no_conversation_come_first_the_newest_first() -> None:
    timer = past("timer", POMODORO, 30)
    saved = SavedProjects(
        (
            SavedProject("Notes", HOME / "Code" / "notes", MADE),
            SavedProject("Clock", HOME / "Code" / "clock", "2026-12-12T11:00:00+00:00"),
        )
    )
    projects, _ = group([timer], HOME, saved)
    assert [p.name for p in projects] == ["Clock", "Notes", "pomodoro"]


def test_a_hidden_folder_shows_no_project_and_none_of_its_conversations() -> None:
    timer = past("timer", POMODORO, 30)
    theme = past("theme", HOME, 25)
    saved = SavedProjects(hidden=frozenset({POMODORO}))
    assert group([timer, theme], HOME, saved) == ([], [theme])


def test_a_conversation_that_made_a_program_but_has_no_project_is_misplaced() -> None:
    timer = past("timer", HOME, 30)
    notes = past("notes", HOME, 20)
    placed = past("placed", POMODORO, 10)
    made = [("timer", "pomodoro"), ("notes", "notes"), ("placed", "pomodoro")]
    still_there = {HOME / "Code" / "pomodoro"}
    assert misplaced([timer, notes, placed], made, HOME, still_there.__contains__) == [
        ("timer", POMODORO)
    ]


def test_a_conversation_in_a_programs_folder_is_about_that_program() -> None:
    assert project_program(POMODORO, HOME) == "pomodoro"
    assert project_program(HOME, HOME) is None
    assert project_program(HOME / "Documents", HOME) is None
    assert project_program(POMODORO / "src", HOME) is None


def test_the_home_folder_is_never_a_project_even_when_saved_or_hidden() -> None:
    """Review of PR 153: a Project saved at home showed empty while its
    Conversations stayed loose, and hiding home hid every loose one."""
    theme = past("theme", HOME, 25)
    saved = SavedProjects((SavedProject("Home", HOME, MADE),), frozenset({HOME}))
    assert group([theme], HOME, saved) == ([], [theme])

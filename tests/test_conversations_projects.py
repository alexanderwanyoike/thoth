"""Creating and removing Projects is a use case over the projects
repository and a clock."""

import time
from pathlib import Path
from threading import Thread

import pytest
from osiris.platform import FakeFileSystem

from thoth.conversations import Projects, SavedProject, SavedProjects
from thoth.conversations.adapters.projects_file import ProjectsFile

HOME = Path("/home/tester")
TIMER = HOME / "Code" / "timer"
MADE = "2026-12-12T10:00:00+00:00"


def test_a_created_project_is_kept_with_the_time_it_was_made() -> None:
    files = FakeFileSystem()
    Projects(ProjectsFile(files, HOME), lambda: MADE).create("Timer", TIMER)

    assert Projects(ProjectsFile(files, HOME), lambda: MADE).read() == SavedProjects(
        (SavedProject("Timer", TIMER, MADE),)
    )


def test_removing_a_project_hides_its_folder_and_never_touches_the_folder() -> None:
    files = FakeFileSystem()
    files.write(TIMER / "main.py", "print('tick')\n")
    projects = Projects(ProjectsFile(files, HOME), lambda: MADE)
    projects.create("Timer", TIMER)
    before = {path: text for path, text in files.files.items() if TIMER in path.parents}

    projects.remove(TIMER)

    assert projects.read() == SavedProjects((), frozenset({TIMER}))
    assert {
        path: text for path, text in files.files.items() if TIMER in path.parents
    } == before
    assert TIMER in files.directories


class SlowRepository:
    """Reads slowly, so two Screens' changes overlap."""

    def __init__(self) -> None:
        self.kept = SavedProjects()

    def read(self) -> SavedProjects:
        kept = self.kept
        time.sleep(0.05)
        return kept

    def keep(self, projects: SavedProjects) -> None:
        self.kept = projects


def test_projects_created_on_two_screens_at_once_are_both_kept() -> None:
    repository = SlowRepository()
    projects = Projects(repository, lambda: MADE)
    folders = [HOME / "Code" / name for name in ("timer", "notes")]
    threads = [Thread(target=projects.create, args=("", folder)) for folder in folders]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert {project.folder for project in repository.kept.projects} == set(folders)


class HalfWrittenRepository(SlowRepository):
    """Empties the file before it fills it, as a real write does."""

    def keep(self, projects: SavedProjects) -> None:
        self.kept = SavedProjects()
        time.sleep(0.05)
        self.kept = projects


def test_a_read_while_a_project_is_created_sees_the_kept_projects() -> None:
    repository = HalfWrittenRepository()
    repository.kept = SavedProjects((SavedProject("Notes", HOME / "notes", MADE),))
    projects = Projects(repository, lambda: MADE)
    creating = Thread(target=projects.create, args=("Timer", TIMER))
    creating.start()
    time.sleep(0.07)

    read = projects.read()
    creating.join()

    assert len(read.projects) == 2


def test_one_folder_written_two_ways_is_one_project() -> None:
    """Review of PR 151: paths were compared as written, so a second form
    of a saved folder made a second entry, and a remove could miss it."""
    projects = Projects(ProjectsFile(FakeFileSystem(), HOME), lambda: MADE)
    projects.create("Timer", HOME / "Code" / "other" / ".." / "timer")
    projects.create("Clock", TIMER)

    assert projects.read().projects == (SavedProject("Clock", TIMER, MADE),)


def test_a_folder_that_is_not_absolute_is_refused() -> None:
    projects = Projects(ProjectsFile(FakeFileSystem(), HOME), lambda: MADE)

    with pytest.raises(ValueError, match="absolute"):
        projects.create("Timer", Path("Code/timer"))
    with pytest.raises(ValueError, match="absolute"):
        projects.remove(Path("Code/timer"))

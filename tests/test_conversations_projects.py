"""Creating and removing Projects is a use case over the projects
repository and a clock."""

from pathlib import Path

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

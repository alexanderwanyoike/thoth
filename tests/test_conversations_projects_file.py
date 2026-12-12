"""The Projects a person creates are kept in a file in their home, so a
restart of the service keeps them."""

import json
from pathlib import Path

from osiris.platform import FakeFileSystem

from thoth.conversations import SavedProjects
from thoth.conversations.adapters.projects_file import PROJECTS_FILE, ProjectsFile

HOME = Path("/home/tester")


def test_no_projects_are_saved_before_anything_is_kept() -> None:
    assert ProjectsFile(FakeFileSystem(), HOME).read() == SavedProjects()


def test_the_file_is_where_the_harness_keeps_the_persons_data() -> None:
    assert PROJECTS_FILE == ".local/share/osiris/harness/projects.json"


def test_what_is_kept_survives_a_restart_of_the_service() -> None:
    files = FakeFileSystem()
    saved = (
        SavedProjects()
        .created("Timer", HOME / "Code" / "timer", "2026-12-12T10:00:00+00:00")
        .removed(HOME / "Music")
    )
    ProjectsFile(files, HOME).keep(saved)

    assert ProjectsFile(files, HOME).read() == saved
    assert json.loads(files.read(HOME / PROJECTS_FILE)) == {
        "projects": [
            {
                "name": "Timer",
                "folder": "/home/tester/Code/timer",
                "made": "2026-12-12T10:00:00+00:00",
            }
        ],
        "hidden": ["/home/tester/Music"],
    }

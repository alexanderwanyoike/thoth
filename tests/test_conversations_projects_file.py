"""The Projects a person creates are kept in a file in their home, so a
restart of the service keeps them."""

import json
from pathlib import Path

import pytest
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


@pytest.mark.parametrize(
    "broken",
    [
        "{not json",
        "[]",
        '{"projects": [{"name": "Timer"}], "hidden": []}',
        # Review of PR 151: values of the wrong type were taken as they came.
        '{"projects": [], "hidden": "ab"}',
        '{"projects": [{"name": 3, "folder": "/x", "made": "t"}], "hidden": []}',
        '{"projects": [{"name": "T", "folder": "x", "made": "t"}], "hidden": []}',
    ],
)
def test_a_broken_file_is_set_aside_and_read_as_no_projects(broken: str) -> None:
    files = FakeFileSystem()
    path = HOME / PROJECTS_FILE
    files.write(path, broken)

    assert ProjectsFile(files, HOME).read() == SavedProjects()
    assert files.read(path.with_name("projects.json.broken")) == broken
    assert ProjectsFile(files, HOME).read() == SavedProjects()
    assert files.read(path.with_name("projects.json.broken")) == broken


class NotText(FakeFileSystem):
    """A file system whose projects file holds bytes that are not UTF-8."""

    def read(self, path: Path) -> str:
        if path == HOME / PROJECTS_FILE:
            raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")
        return super().read(path)


def test_a_projects_file_that_is_not_text_is_set_aside() -> None:
    """Review of PR 151: the read was outside the guard, so the error went
    up through the history and the sidebar."""
    files = NotText()
    path = HOME / PROJECTS_FILE
    files.write_bytes(path, b"\xff\xfe")

    assert ProjectsFile(files, HOME).read() == SavedProjects()
    assert files.blobs[path.with_name("projects.json.broken")] == b"\xff\xfe"


def test_a_second_broken_file_does_not_replace_the_first() -> None:
    """Review of PR 151: each broken file may hold Projects worth saving."""
    files = FakeFileSystem()
    path = HOME / PROJECTS_FILE
    files.write(path, "{first")
    ProjectsFile(files, HOME).read()
    files.write(path, "{second")
    ProjectsFile(files, HOME).read()

    assert files.read(path.with_name("projects.json.broken")) == "{first"
    assert files.read(path.with_name("projects.json.broken.1")) == "{second"

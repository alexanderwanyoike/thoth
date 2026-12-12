from pathlib import Path

from osiris.platform import FileSystem

from thoth.conversations.domain import SavedProjects

#: Relative to the home: the person's own data, kept with the Harness's.
PROJECTS_FILE = ".local/share/osiris/harness/projects.json"


class ProjectsFile:
    """The Projects the person created, as JSON."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._path = home / PROJECTS_FILE

    def read(self) -> SavedProjects:
        return SavedProjects()

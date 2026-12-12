import json
from pathlib import Path

from osiris.platform import FileSystem

from thoth.conversations.domain import SavedProject, SavedProjects

#: Relative to the home: the person's own data, kept with the Harness's.
PROJECTS_FILE = ".local/share/osiris/harness/projects.json"


class ProjectsFile:
    """The Projects the person created, as JSON."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._path = home / PROJECTS_FILE

    def read(self) -> SavedProjects:
        if not self._files.exists(self._path):
            return SavedProjects()
        kept = json.loads(self._files.read(self._path))
        return SavedProjects(
            tuple(
                SavedProject(project["name"], Path(project["folder"]), project["made"])
                for project in kept["projects"]
            ),
            frozenset(Path(folder) for folder in kept["hidden"]),
        )

    def keep(self, projects: SavedProjects) -> None:
        self._files.write(
            self._path,
            json.dumps(
                {
                    "projects": [
                        {
                            "name": project.name,
                            "folder": str(project.folder),
                            "made": project.made,
                        }
                        for project in projects.projects
                    ],
                    "hidden": sorted(str(folder) for folder in projects.hidden),
                },
                indent=2,
            ),
        )

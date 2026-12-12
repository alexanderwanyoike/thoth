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
        try:
            return _decoded(self._files.read(self._path))
        except ValueError, KeyError, TypeError:
            self._files.copy(self._path, self._aside())
            self.keep(SavedProjects())
            return SavedProjects()

    def _aside(self) -> Path:
        aside = self._path.with_name(f"{self._path.name}.broken")
        count = 0
        while self._files.exists(aside):
            count += 1
            aside = self._path.with_name(f"{self._path.name}.broken.{count}")
        return aside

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


def _decoded(text: str) -> SavedProjects:
    kept = json.loads(text)
    return SavedProjects(
        tuple(
            SavedProject(
                _text(project["name"]),
                _folder(project["folder"]),
                _text(project["made"]),
            )
            for project in map(_entry, _list(kept["projects"]))
        ),
        frozenset(_folder(folder) for folder in _list(kept["hidden"])),
    )


def _list(value: object) -> list[object]:
    if not isinstance(value, list):
        raise TypeError(value)
    return value


def _entry(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError(value)
    return value


def _text(value: object) -> str:
    if not isinstance(value, str):
        raise TypeError(value)
    return value


def _folder(value: object) -> Path:
    folder = Path(_text(value))
    if not folder.is_absolute():
        raise ValueError(value)
    return folder

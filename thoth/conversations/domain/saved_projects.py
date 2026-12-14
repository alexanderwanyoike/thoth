import os
from dataclasses import dataclass, replace
from pathlib import Path

from thoth.conversations.domain.saved_project import SavedProject


@dataclass(frozen=True)
class SavedProjects:
    """The Projects the person created, and the folders they removed."""

    projects: tuple[SavedProject, ...] = ()
    hidden: frozenset[Path] = frozenset()

    def created(self, name: str, folder: Path, made: str) -> SavedProjects:
        folder = _plain(folder)
        named = name if name.strip() else folder.name
        shown = self.hidden - {folder}
        if any(project.folder == folder for project in self.projects):
            return SavedProjects(
                tuple(
                    replace(project, name=named)
                    if project.folder == folder
                    else project
                    for project in self.projects
                ),
                shown,
            )
        return SavedProjects((*self.projects, SavedProject(named, folder, made)), shown)

    def removed(self, folder: Path) -> SavedProjects:
        folder = _plain(folder)
        return SavedProjects(
            tuple(project for project in self.projects if project.folder != folder),
            self.hidden | {folder},
        )


def _plain(folder: Path) -> Path:
    """The folder written one way. Links are not followed, as no code here
    reads the folder."""
    if not folder.is_absolute():
        raise ValueError(f"A Project's folder must be absolute: {folder}")
    return Path(os.path.normpath(folder))

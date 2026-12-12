from dataclasses import dataclass, replace
from pathlib import Path

from thoth.conversations.domain.saved_project import SavedProject


@dataclass(frozen=True)
class SavedProjects:
    """The Projects the person created, and the folders they removed."""

    projects: tuple[SavedProject, ...] = ()
    hidden: frozenset[Path] = frozenset()

    def created(self, name: str, folder: Path, made: str) -> SavedProjects:
        named = name if name.strip() else folder.name
        if any(project.folder == folder for project in self.projects):
            return replace(
                self,
                projects=tuple(
                    replace(project, name=named)
                    if project.folder == folder
                    else project
                    for project in self.projects
                ),
            )
        return SavedProjects(
            (*self.projects, SavedProject(named, folder, made)), self.hidden
        )

    def removed(self, folder: Path) -> SavedProjects:
        return SavedProjects(
            tuple(project for project in self.projects if project.folder != folder),
            self.hidden | {folder},
        )

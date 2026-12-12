from dataclasses import dataclass
from pathlib import Path

from thoth.conversations.domain.saved_project import SavedProject


@dataclass(frozen=True)
class SavedProjects:
    """The Projects the person created, and the folders they removed."""

    projects: tuple[SavedProject, ...] = ()
    hidden: frozenset[Path] = frozenset()

    def created(self, name: str, folder: Path, made: str) -> SavedProjects:
        return SavedProjects(
            (*self.projects, SavedProject(name, folder, made)), self.hidden
        )

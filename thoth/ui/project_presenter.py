"""The Project button in a new Conversation's composer, decided without GTK."""

from dataclasses import dataclass
from pathlib import Path

from thoth.conversations import Conversation, SavedProjects

NO_PROJECT = "No project"


@dataclass(frozen=True)
class ProjectChoice:
    name: str
    folder: Path | None


@dataclass(frozen=True)
class ProjectButton:
    face: str
    choices: tuple[ProjectChoice, ...]


def project_button(saved: SavedProjects, conversation: Conversation) -> ProjectButton:
    by_name = sorted(saved.projects, key=lambda project: project.name.casefold())
    face = next(
        (p.name for p in by_name if p.folder == conversation.folder), NO_PROJECT
    )
    return ProjectButton(
        face,
        (
            ProjectChoice(NO_PROJECT, None),
            *(ProjectChoice(project.name, project.folder) for project in by_name),
        )
    )

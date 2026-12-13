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
    choices: tuple[ProjectChoice, ...]


def project_button(saved: SavedProjects, _conversation: Conversation) -> ProjectButton:
    by_name = sorted(saved.projects, key=lambda project: project.name.casefold())
    return ProjectButton(
        (
            ProjectChoice(NO_PROJECT, None),
            *(ProjectChoice(project.name, project.folder) for project in by_name),
        )
    )

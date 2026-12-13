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
    shown: bool


def project_button(saved: SavedProjects, conversation: Conversation) -> ProjectButton:
    by_name = sorted(saved.projects, key=lambda project: project.name.casefold())
    folder = conversation.folder
    face = next(
        (p.name for p in by_name if p.folder == folder),
        NO_PROJECT if folder is None else folder.name,
    )
    return ProjectButton(
        face,
        (
            ProjectChoice(NO_PROJECT, None),
            *(ProjectChoice(project.name, project.folder) for project in by_name),
        ),
        conversation.session is None and not conversation.turns,
    )

"""What the sidebar shows of the history, decided without GTK."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from thoth.conversations import SavedProjects
from thoth.engine import Past
from thoth.history import group
from thoth.status import Status


@dataclass(frozen=True)
class ConversationRow:
    session: str
    title: str
    status: Status | None = None
    current: bool = False
    #: Done while the person was away, so it stands out until read.
    unread: bool = False


@dataclass(frozen=True)
class ProjectRow:
    name: str
    folder: Path
    conversations: tuple[ConversationRow, ...]


@dataclass(frozen=True)
class SidebarView:
    projects: tuple[ProjectRow, ...]
    loose: tuple[ConversationRow, ...]


def sidebar_view(
    pasts: Sequence[Past],
    home: Path,
    saved: SavedProjects,
    *,
    current: str | None,
    statuses: Mapping[str, Status],
) -> SidebarView:
    def row(past: Past) -> ConversationRow:
        status = statuses.get(past.session)
        return ConversationRow(
            past.session,
            past.title or "Untitled",
            status,
            current=past.session == current,
            unread=status is Status.DONE,
        )

    projects, loose = group(list(pasts), home, saved)
    return SidebarView(
        tuple(
            ProjectRow(p.name, p.folder, tuple(row(c) for c in p.conversations))
            for p in projects
        ),
        tuple(row(past) for past in loose),
    )


@dataclass(frozen=True)
class DeletingView:
    """What the dialog asks before a Conversation is deleted."""

    heading: str
    body: str
    confirm: str


def deleting_view(title: str) -> DeletingView:
    return DeletingView(
        heading=f"Delete “{title}”?",
        body=(
            "This erases the conversation from opencode and from Osiris, "
            "and cannot be undone. What it did stays done: a Theme "
            "applied or a Program made is not removed."
        ),
        confirm="Delete",
    )


@dataclass(frozen=True)
class NewProject:
    """What the New project dialog holds before Create."""

    name: str = ""
    folder: Path | None = None

    @property
    def can_create(self) -> bool:
        return self.folder is not None

    def with_folder(self, folder: Path) -> NewProject:
        filled = self.folder.name if self.folder else ""
        typed = self.name not in ("", filled)
        return NewProject(self.name if typed else folder.name, folder)

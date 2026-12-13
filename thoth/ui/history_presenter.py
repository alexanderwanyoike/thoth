"""What the sidebar shows of the history, decided without GTK."""

from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass
from pathlib import Path

from thoth.conversations import SavedProjects
from thoth.engine import ModelRef, Past
from thoth.history import group
from thoth.model_menu import KnownModels, button_face, maker_of
from thoth.status import Status, most_urgent


@dataclass(frozen=True)
class ConversationRow:
    session: str
    title: str
    status: Status | None = None
    current: bool = False
    #: Done while the person was away, so it stands out until read.
    unread: bool = False
    model: ModelRef | None = None

    def model_details(self, known: KnownModels) -> tuple[str | None, str | None]:
        if self.model is None:
            return None, None
        face = button_face(self.model, known)
        return face.name, face.maker or maker_of(self.model.model)


@dataclass(frozen=True)
class ProjectRow:
    name: str
    folder: Path
    conversations: tuple[ConversationRow, ...]
    folded: bool = False
    status: Status | None = None


@dataclass(frozen=True)
class SidebarView:
    projects: tuple[ProjectRow, ...]
    loose: tuple[ConversationRow, ...]
    loose_folded: bool = False
    loose_status: Status | None = None


# Why: saved Projects and folds met in a merge; the next commit joins them.
def sidebar_view(  # noqa: PLR0913
    pasts: Sequence[Past],
    home: Path,
    saved: SavedProjects,
    *,
    current: str | None,
    statuses: Mapping[str, Status],
    folded: Set[Path] = frozenset(),
) -> SidebarView:
    def row(past: Past) -> ConversationRow:
        status = statuses.get(past.session)
        return ConversationRow(
            past.session,
            past.title or "Untitled",
            status,
            current=past.session == current,
            unread=status is Status.DONE,
            model=past.model,
        )

    def visible(folder: Path, items: list[Past]) -> tuple[ConversationRow, ...]:
        return () if folder in folded else tuple(row(item) for item in items)

    def hidden_status(folder: Path, items: list[Past]) -> Status | None:
        if folder not in folded:
            return None
        return most_urgent(statuses.get(item.session) for item in items)

    projects, loose = group(list(pasts), home, saved)
    return SidebarView(
        tuple(
            ProjectRow(
                p.name,
                p.folder,
                visible(p.folder, p.conversations),
                folded=p.folder in folded,
                status=hidden_status(p.folder, p.conversations),
            )
            for p in projects
        ),
        visible(home, loose),
        loose_folded=bool(loose) and home in folded,
        loose_status=hidden_status(home, loose),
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

from dataclasses import dataclass, field

from thoth.conversations.domain.saved_projects import SavedProjects
from thoth.engine import Past


@dataclass(frozen=True)
class HistoryRead:
    """The past Conversations, newest first, those just moved into a
    Project, and the Projects the person created."""

    pasts: list[Past]
    moved: frozenset[str]
    projects: SavedProjects = field(default_factory=SavedProjects)

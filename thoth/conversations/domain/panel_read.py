from dataclasses import dataclass

from thoth.connectors import State
from thoth.context import ContextUse
from thoth.conversations.domain.workspace_location import WorkspaceLocation


@dataclass(frozen=True)
class PanelRead:
    location: WorkspaceLocation
    branch: str
    connectors: dict[str, State]
    context: ContextUse | None
    window: int

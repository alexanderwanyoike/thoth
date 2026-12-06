from pathlib import Path

from thoth.way_in.panel_read import PanelRead
from thoth.way_in.workspace_location import WorkspaceLocation
from thoth.way_in.workspace_parts import WorkspaceParts
from thoth.where import branch, project_name


class InProcessWorkspace:
    def __init__(self, parts: WorkspaceParts) -> None:
        self._parts = parts

    def location(
        self, session: str | None, draft_folder: Path | None
    ) -> WorkspaceLocation:
        known = self._parts.folder(session) if session is not None else None
        folder = known or draft_folder or self._parts.home
        return WorkspaceLocation(folder, project_name(folder, self._parts.home))

    def panel(self, session: str | None, draft_folder: Path | None) -> PanelRead:
        parts = self._parts
        location = self.location(session, draft_folder)
        states = parts.connectors.states(location.folder)
        conversation = parts.live.get(session) if session is not None else None
        model = (
            conversation.model if conversation is not None else None
        ) or parts.default_model()
        context = parts.contexts().context_use(session) if session is not None else None
        window = (
            next((info.context for info in parts.models() if info.ref == model), 0)
            if model and context
            else 0
        )
        return PanelRead(
            location, branch(parts.runner(), location.folder), states, context, window
        )

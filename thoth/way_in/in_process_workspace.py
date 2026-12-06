from pathlib import Path

from thoth.way_in.workspace_location import WorkspaceLocation
from thoth.way_in.workspace_parts import WorkspaceParts
from thoth.where import project_name


class InProcessWorkspace:
    def __init__(self, parts: WorkspaceParts) -> None:
        self._parts = parts

    def location(
        self, session: str | None, draft_folder: Path | None
    ) -> WorkspaceLocation:
        known = self._parts.folder(session) if session is not None else None
        folder = known or draft_folder or self._parts.home
        return WorkspaceLocation(folder, project_name(folder, self._parts.home))

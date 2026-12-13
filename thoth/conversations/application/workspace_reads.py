from pathlib import Path

from thoth.conversations.application.workspace_parts import WorkspaceParts
from thoth.conversations.domain import PanelRead, WorkspaceLocation
from thoth.programs import Installed, Program
from thoth.where import branch, project_name


class WorkspaceReads:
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
        states = parts.connector_states(location.folder)
        conversation = parts.conversation(session) if session is not None else None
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

    def canvas(
        self, session: str | None, draft_folder: Path | None
    ) -> list[tuple[Program, list[Path]]]:
        parts = self._parts
        folder = self.location(session, draft_folder).folder
        earlier = parts.worked(session) if session is not None else []
        conversation = parts.conversation(session) if session is not None else None
        current = conversation.programs if conversation is not None else []
        known = {program.name: program for program in self.programs()}
        sources = {
            known[name].source: known[name]
            for name in [*earlier, *current]
            if name in known
        }
        result: list[tuple[Program, list[Path]]] = []
        if folder != parts.home:
            here = next((p for p in known.values() if p.source == folder), None)
            files = parts.project_files(folder)
            if here or files:
                result.append((here or _canvas_folder(folder), files))
            sources.pop(folder, None)
        result.extend((p, parts.project_files(p.source)) for p in sources.values())
        return result

    def programs(self) -> list[Program]:
        return self._parts.catalog().programs()

    def files(self, name: str | Path) -> list[Path]:
        if isinstance(name, Path):
            return self._parts.project_files(name)
        return self._parts.catalog().files(name)

    def label_of(self, name: str) -> str:
        return self._parts.catalog().label_of(name)


def _canvas_folder(folder: Path) -> Program:
    """Use the Canvas wire format without adding a Project to the Program catalog."""
    return Program(
        folder.name, folder.name, "", None, "", (), folder, Installed.NOT_INSTALLED
    )

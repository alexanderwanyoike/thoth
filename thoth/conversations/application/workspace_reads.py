from pathlib import Path

from thoth.conversations.application.workspace_parts import WorkspaceParts
from thoth.conversations.domain import PanelRead, WorkspaceLocation
from thoth.history import project_program
from thoth.programs import Program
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
        if context is not None and context.window:
            window = context.window
        return PanelRead(
            location, branch(parts.runner(), location.folder), states, context, window
        )

    def canvas(
        self, session: str | None, draft_folder: Path | None
    ) -> list[tuple[Program, list[Path]]]:
        parts = self._parts
        location = self.location(session, draft_folder)
        here = project_program(location.folder, parts.home)
        earlier = parts.worked(session) if session is not None else []
        conversation = parts.conversation(session) if session is not None else None
        current = conversation.programs if conversation is not None else []
        names = list(dict.fromkeys([*([here] if here else []), *earlier, *current]))
        catalog = parts.catalog()
        known = {program.name: program for program in catalog.programs()}
        return [(known[name], catalog.files(name)) for name in names if name in known]

    def programs(self) -> list[Program]:
        return self._parts.catalog().programs()

    def files(self, name: str) -> list[Path]:
        return self._parts.catalog().files(name)

    def label_of(self, name: str) -> str:
        return self._parts.catalog().label_of(name)

from pathlib import Path
from typing import cast

from thoth.conversations import PanelRead, WorkspaceLocation
from thoth.programs import Program
from thoth.way_in.kept_reads import KeptReads
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_area import SocketArea

_PROGRAMS_TTL = 2.0


class SocketWorkspace(SocketArea):
    def __init__(self, rpc: RpcClient, home: Path) -> None:
        super().__init__(rpc)
        self._home = home
        self._kept = KeptReads[str, list[Program]](_PROGRAMS_TTL)

    def clear_cache(self) -> None:
        self._kept.clear()

    def location(
        self, session: str | None, draft_folder: Path | None
    ) -> WorkspaceLocation:
        return self._read_or(
            "workspace.location",
            WorkspaceLocation(draft_folder or self._home, ""),
            session,
            draft_folder,
        )

    def panel(self, session: str | None, draft_folder: Path | None) -> PanelRead:
        return cast(PanelRead, self._call("workspace.panel", session, draft_folder))

    def canvas(
        self, session: str | None, draft_folder: Path | None
    ) -> list[tuple[Program, list[Path]]]:
        return cast(
            list[tuple[Program, list[Path]]],
            self._call("workspace.canvas", session, draft_folder),
        )

    def programs(self) -> list[Program]:
        kept = self._kept.read(
            "programs",
            lambda: self._answered_or("workspace.programs", list[Program]()),
        )
        return list(kept)

    def files(self, name: str | Path) -> list[Path]:
        return cast(list[Path], self._call("workspace.files", name))

    def label_of(self, name: str) -> str:
        return cast(str, self._call("workspace.label_of", name))

from collections.abc import Callable
from pathlib import Path

from thoth.conversations.domain.history_read import HistoryRead
from thoth.conversations.ports import PastConversations, ProjectsRead, WorkedOn
from thoth.history import misplaced


class LoadHistory:
    def __init__(
        self,
        pasts: PastConversations,
        log: WorkedOn,
        exists: Callable[[Path], bool],
        home: Path,
        projects: ProjectsRead,
    ) -> None:
        self._pasts = pasts
        self._log = log
        self._exists = exists
        self._home = home
        self._projects = projects

    def load(self) -> HistoryRead:
        """The history, after moving Conversations from before the Harness
        moved them itself."""
        pasts = self._pasts.conversations()
        moves = misplaced(
            pasts, self._log.programs_worked_on(), self._home, self._exists
        )
        for session, folder in moves:
            self._pasts.move(session, folder)
        if moves:
            pasts = self._pasts.conversations()
        return HistoryRead(
            pasts,
            frozenset(session for session, _ in moves),
            self._projects.read(),
        )

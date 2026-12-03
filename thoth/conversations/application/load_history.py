from pathlib import Path

from osiris.platform import FileSystem

from thoth.conversations.domain.history_read import HistoryRead
from thoth.conversations.ports import PastConversations, WorkedOn
from thoth.history import misplaced


class LoadHistory:
    def __init__(
        self, pasts: PastConversations, log: WorkedOn, files: FileSystem, home: Path
    ) -> None:
        self._pasts = pasts
        self._log = log
        self._files = files
        self._home = home

    def load(self) -> HistoryRead:
        """The history, after moving Conversations from before the Harness
        moved them itself."""
        pasts = self._pasts.conversations()
        moves = misplaced(
            pasts, self._log.programs_worked_on(), self._home, self._files.exists
        )
        for session, folder in moves:
            self._pasts.move(session, folder)
        if moves:
            pasts = self._pasts.conversations()
        return HistoryRead(pasts, frozenset(session for session, _ in moves))

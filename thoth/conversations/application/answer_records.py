from collections.abc import Callable
from pathlib import Path

from osiris.platform import HttpError

from thoth.conversations.application.credit_shell_commits import credit_shell_commits
from thoth.conversations.domain import Conversation
from thoth.conversations.ports import AnswerFolders, AnswerLog, ProgramHistory
from thoth.history import CODE_DIR, project_program


class AnswerRecords:
    def __init__(
        self,
        log: AnswerLog,
        history: Callable[[], ProgramHistory],
        folders: AnswerFolders,
        home: Path,
    ) -> None:
        self._log = log
        self._history = history
        self._folders = folders
        self._home = home

    def ran(self, session: str, conversation: Conversation) -> None:
        ran = self._log.ran_by_question(session)
        conversation.ran(ran[-1] if ran else [])

    def credit(self, session: str) -> None:
        try:
            folder = self._folders.folder_of(session)
        except HttpError:
            folder = None
        project = project_program(folder, self._home) if folder is not None else None
        credit_shell_commits(self._log, self._history(), session, project)

    def read(self, session: str, conversation: Conversation) -> Path | None:
        asked = self._log.changes_by_question(session)
        changes = asked[-1] if asked else []
        conversation.changed(changes)
        proposed = self._log.proposals_by_question(session)
        conversation.proposed(proposed[-1] if proposed else [])
        program = next((c.program for c in changes if c.program), None)
        return self._home / CODE_DIR / program if program is not None else None

    def move(self, session: str, folder: Path) -> None:
        self._folders.worked_on(session, folder)

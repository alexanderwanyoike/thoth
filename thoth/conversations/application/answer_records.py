from collections.abc import Callable
from pathlib import Path

from thoth.conversations.application.credit_shell_commits import credit_shell_commits
from thoth.conversations.domain import Conversation, Turn
from thoth.conversations.domain.question_record import QuestionRecord
from thoth.conversations.ports import AnswerFolders, AnswerLog, ProgramHistory
from thoth.engine import EngineError
from thoth.history import CODE_DIR, project_program
from thoth.log import Change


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

    def capture(self, session: str) -> QuestionRecord:
        changes = self._log.changes_by_question(session)
        proposals = self._log.proposals_by_question(session)
        return QuestionRecord(
            len(changes) - 1 if changes else None,
            self._log.asked_at(session),
            changes[-1] if changes else [],
            proposals[-1] if proposals else [],
        )

    def credit(
        self, session: str, record: QuestionRecord | None = None
    ) -> list[Change]:
        try:
            folder = self._folders.folder_of(session)
        except EngineError:
            folder = None
        project = project_program(folder, self._home) if folder is not None else None
        return credit_shell_commits(
            self._log, self._history(), session, project, record=record
        )

    def apply(
        self, record: QuestionRecord, changes: list[Change], turn: Turn
    ) -> Path | None:
        turn.changes = changes
        turn.proposals = record.proposals
        program = next((c.program for c in changes if c.program), None)
        return self._home / CODE_DIR / program if program is not None else None

    def move(self, session: str, folder: Path) -> None:
        self._folders.worked_on(session, folder)

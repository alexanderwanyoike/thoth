from thoth.conversations.application.answer_records import AnswerRecords
from thoth.conversations.application.live_conversations import LiveConversations
from thoth.conversations.domain import AnswerRecorded, Change, Conversation, Turn
from thoth.conversations.domain.question_record import QuestionRecord
from thoth.conversations.ports import Reports, Work
from thoth.engine import Failed, Finished, Stopped, ToolFinished
from thoth.log import Change as ProgramChange


class AnswerWork:
    def __init__(
        self,
        live: LiveConversations,
        records: AnswerRecords,
        run: Work,
        reports: Reports,
    ) -> None:
        self._live = live
        self._records = records
        self._run = run
        self._reports = reports

    def ran(self, change: Change) -> None:
        conversation = self._live.get(change.session)
        if conversation is not None and isinstance(
            change, ToolFinished | Finished | Stopped | Failed
        ):
            self._records.ran(change.session, conversation)

    def ended(self, change: Change) -> None:
        if not isinstance(change, Finished | Stopped | Failed):
            return
        session = change.session
        conversation = self._live.get(session)
        if conversation is None or not conversation.turns:
            return
        ended = conversation.turns[-1]
        record = self._records.capture(session)
        self._run(
            lambda: self._records.credit(session, record),
            lambda changes: self._recorded(
                session, conversation, ended, record, changes
            ),
        )

    def _recorded(
        self,
        session: str,
        conversation: Conversation,
        ended: Turn,
        record: QuestionRecord,
        changes: list[ProgramChange],
    ) -> None:
        if self._live.get(session) is conversation and any(
            turn is ended for turn in conversation.turns
        ):
            folder = self._records.apply(record, changes, ended)
            self._reports.report(AnswerRecorded(session))
            if folder is not None:
                self._run(
                    lambda: self._records.move(session, folder),
                    lambda _: self._reports.report(AnswerRecorded(session)),
                )
            return
        self._reports.report(AnswerRecorded(session))

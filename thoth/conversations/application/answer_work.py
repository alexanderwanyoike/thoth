from thoth.conversations.application.answer_records import AnswerRecords
from thoth.conversations.application.live_conversations import LiveConversations
from thoth.conversations.domain import AnswerRecorded, Change, Conversation, Turn
from thoth.conversations.ports import Reports, Work
from thoth.engine import Failed, Finished, Stopped, ToolFinished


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
        self._run(
            lambda: self._records.credit(session),
            lambda _: self._recorded(session, conversation, ended),
        )

    def _recorded(self, session: str, conversation: Conversation, ended: Turn) -> None:
        if self._live.get(session) is conversation and conversation.turns[-1] is ended:
            folder = self._records.read(session, conversation)
            self._reports.report(AnswerRecorded(session))
            if folder is not None:
                self._run(
                    lambda: self._records.move(session, folder),
                    lambda _: self._reports.report(AnswerRecorded(session)),
                )
            return
        self._reports.report(AnswerRecorded(session))

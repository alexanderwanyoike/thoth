from thoth.conversations.domain import Conversation
from thoth.conversations.ports import AnswerLog


class AnswerRecords:
    def __init__(self, log: AnswerLog) -> None:
        self._log = log

    def ran(self, session: str, conversation: Conversation) -> None:
        ran = self._log.ran_by_question(session)
        conversation.ran(ran[-1] if ran else [])

"""A past Conversation, opened, gets back what Thoth recorded beside the
Engine's turns."""

from pathlib import Path

from osiris.platform import FakeFileSystem

from tests.test_conversations_history import Kept
from thoth.conversations import HistoryDetails, LiveConversations, PastRecords, Unread
from thoth.engine import Attachment, PastTurn
from thoth.log import LOG_FILE, HarnessLog

SHOT = Attachment("a1", "image/png", "shot.png", Path("/kept/ses_1/a1"), 4)


class Sent:
    def sent_in(self, session: str) -> dict[str, tuple[Attachment, ...]]:
        return {"msg_2": (SHOT,)} if session == "ses_1" else {}


def test_a_reopened_conversation_shows_the_pictures_each_question_was_sent_with() -> (
    None
):
    log = HarnessLog(FakeFileSystem(), Path("/home/tester") / LOG_FILE)
    details = HistoryDetails(
        LiveConversations(),
        Unread(Kept()),
        PastRecords(log, Sent()),
        frozenset,
        lambda _session: None,
    )

    talk = details.restored(
        "ses_1",
        [
            PastTurn("hello", "hi", None, message="msg_1"),
            PastTurn("what is this?", "a cat", None, message="msg_2"),
        ],
    )

    assert [turn.attachments for turn in talk.turns] == [(), (SHOT,)]

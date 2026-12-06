from types import SimpleNamespace

from tests.test_conversations_unread import Kept
from thoth.conversations import (
    Conversation,
    ConversationNotices,
    LiveConversations,
    ScreenPresence,
    Unread,
)
from thoth.engine import Finished, Text


def test_an_answer_seen_on_either_screen_does_not_become_unread() -> None:
    live, screens, unread = LiveConversations(), ScreenPresence(), Unread(Kept())
    notices = []
    jobs = ConversationNotices(
        live,
        screens,
        unread,
        SimpleNamespace(send=lambda session, notice: notices.append((session, notice))),
    )
    first = Conversation()
    first.asked("first")
    live.keep("ses_1", first)
    screens.show("one", "ses_1", visible=False)
    screens.show("two", "ses_1", visible=True)
    event = Finished("ses_1")
    live.apply(event)
    jobs.changed(event)
    assert unread.sessions() == frozenset()
    assert notices == []

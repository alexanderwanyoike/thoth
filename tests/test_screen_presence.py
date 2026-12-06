from types import SimpleNamespace

from tests.test_conversations_unread import Kept
from thoth.conversations import (
    Conversation,
    ConversationNotices,
    LiveConversations,
    ScreenPresence,
    Unread,
)
from thoth.engine import Finished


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


def test_an_answer_no_visible_screen_shows_becomes_unread_with_a_notice() -> None:
    from thoth.conversations import Notice
    from thoth.engine import Text

    live, screens, unread = LiveConversations(), ScreenPresence(), Unread(Kept())
    sent = []
    job = ConversationNotices(
        live,
        screens,
        unread,
        SimpleNamespace(send=lambda session, notice: sent.append((session, notice))),
    )
    conversation = Conversation()
    conversation.asked("first")
    live.keep("ses_1", conversation)
    screens.show("one", "ses_1", visible=False)
    screens.show("two", "ses_2", visible=True)
    live.apply(Text("ses_1", "answer"))
    event = Finished("ses_1")
    live.apply(event)
    job.changed(event)

    assert unread.sessions() == {"ses_1"}
    assert sent == [("ses_1", Notice("Osiris replied", "first\nanswer"))]


def test_a_card_waiting_away_from_every_visible_screen_sends_a_notice() -> None:
    from thoth.engine import Action
    from thoth.permissions import Asking

    live, screens, unread = LiveConversations(), ScreenPresence(), Unread(Kept())
    sent = []
    job = ConversationNotices(
        live,
        screens,
        unread,
        SimpleNamespace(send=lambda session, notice: sent.append((session, notice))),
    )
    conversation = Conversation()
    conversation.asked("first")
    live.keep("ses_1", conversation)
    event = Asking("ses_1", "per_1", Action.READ, ("file.txt",))
    live.apply(event)
    job.changed(event)

    assert len(sent) == 1 and sent[0][0] == "ses_1"
    assert unread.sessions() == frozenset()


def test_bringing_back_an_unread_conversation_withdraws_its_notice() -> None:
    unread, withdrawn = Unread(Kept()), []
    unread.ended(Finished("ses_1"), looking=False)
    job = ConversationNotices(
        LiveConversations(),
        ScreenPresence(),
        unread,
        SimpleNamespace(withdraw=withdrawn.append),
    )

    assert job.read_if_unread("ses_1")
    assert not job.read_if_unread("ses_1")
    assert unread.sessions() == frozenset()
    assert withdrawn == ["ses_1"]


def test_a_visible_screen_reads_the_conversation_it_shows() -> None:
    unread, withdrawn = Unread(Kept()), []
    unread.ended(Finished("ses_1"), looking=False)
    job = ConversationNotices(
        LiveConversations(),
        ScreenPresence(),
        unread,
        SimpleNamespace(withdraw=withdrawn.append),
    )

    assert not job.show("first", "ses_1", visible=False)
    assert job.show("second", "ses_1", visible=True)
    assert unread.sessions() == frozenset()
    assert withdrawn == ["ses_1"]


def test_a_history_read_dispatches_state_and_withdrawal_together() -> None:
    from collections.abc import Callable

    unread, withdrawn = Unread(Kept()), []
    unread.ended(Finished("ses_1"), looking=False)
    pending: list[Callable[[], None]] = []
    job = ConversationNotices(
        LiveConversations(),
        ScreenPresence(),
        unread,
        SimpleNamespace(withdraw=withdrawn.append),
        pending.append,
    )

    job.read("ses_1")
    assert unread.sessions() == {"ses_1"}
    assert withdrawn == []
    pending.pop()()
    assert unread.sessions() == frozenset()
    assert withdrawn == ["ses_1"]


def test_history_read_withdraws_a_notice_from_before_restart() -> None:
    withdrawn: list[str] = []
    job = ConversationNotices(
        LiveConversations(),
        ScreenPresence(),
        Unread(Kept()),
        SimpleNamespace(withdraw=withdrawn.append),
    )

    job.read("ses_1")
    job.read("ses_1")
    assert withdrawn == ["ses_1"]


def test_visible_presence_withdraws_the_notice_for_a_waiting_card() -> None:
    from thoth.engine import Action
    from thoth.permissions import Asking

    live, screens, unread = LiveConversations(), ScreenPresence(), Unread(Kept())
    sent, withdrawn = [], []
    job = ConversationNotices(
        live,
        screens,
        unread,
        SimpleNamespace(
            send=lambda session, notice: sent.append(session),
            withdraw=withdrawn.append,
        ),
    )
    conversation = Conversation()
    conversation.asked("first")
    live.keep("ses_1", conversation)
    event = Asking("ses_1", "per_1", Action.READ, ("file.txt",))
    live.apply(event)
    job.changed(event)

    assert sent == ["ses_1"]
    job.show("screen", "ses_1", visible=True)
    assert withdrawn == ["ses_1"]
    assert unread.sessions() == frozenset()

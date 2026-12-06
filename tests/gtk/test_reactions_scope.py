from types import SimpleNamespace

from thoth.conversations import ConversationRefreshed
from thoth.ui.engine_reactions import EngineReactions


def test_history_notification_does_not_fetch_an_unshown_conversation():
    loaded = []

    def lookup(_session):
        raise AssertionError("History notice must not fetch a Conversation")

    host = SimpleNamespace(
        conversation_of=lookup, load_history=lambda: loaded.append(True)
    )
    change = ConversationRefreshed("ses_other", history=True)
    for subscriber in EngineReactions(host).subscribers():
        subscriber(change)
    assert loaded == [True]


def test_deleted_callback_keeps_a_new_selection():
    from thoth.conversations import Conversation
    from thoth.ui.conversation_history import ConversationHistory

    current = Conversation(session="new")
    host = SimpleNamespace(
        session="new",
        conversation=current,
        load_history=lambda: None,
        window=lambda: SimpleNamespace(clear=lambda: None, refresh=lambda: None),
        update_canvas=lambda: None,
    )
    ConversationHistory(host, None).deleted("old", on_screen=True)
    assert host.conversation is current

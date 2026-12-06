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

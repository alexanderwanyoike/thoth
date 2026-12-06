from thoth.conversations import Conversation
from thoth.way_in.conversations_view import ConversationsView


def talk(answer):
    found = Conversation(session="ses_1")
    found.asked("question").answer = answer
    return found


def test_projection_rejects_old_snapshots_and_resets_on_reconnect():
    view = ConversationsView(lambda work: work())
    first, accepted = view.snapshot(talk("new"), 4)
    assert accepted
    again, accepted = view.snapshot(talk("old"), 3)
    assert not accepted
    assert first is again
    assert again.turns[-1].answer == "new"
    view.reset_sequences()
    after, accepted = view.snapshot(talk("restored"), 0)
    assert accepted
    assert after is first
    assert after.turns[-1].answer == "restored"

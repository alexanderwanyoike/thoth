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


def test_a_newer_projection_does_not_drop_an_ordered_report():
    from thoth.engine import Text
    from thoth.way_in.change import encode_change
    from thoth.way_in.conversation import encode_conversation
    from thoth.way_in.socket_events import SocketEvents

    view = ConversationsView(lambda work: work())
    view.snapshot(talk("new"), 5)
    events = SocketEvents(view, None, None, None)
    received = []
    events.subscribe(received.append)
    earlier = Text("ses_1", "old")
    events.receive(
        "Changed",
        {
            "change": encode_change(earlier, 3),
            "snapshot": encode_conversation(talk("old"), 3),
        },
    )
    assert received == [earlier]
    assert view.get("ses_1").turns[-1].answer == "new"


def test_a_removed_conversation_is_not_cached_on_a_screen():
    from thoth.way_in.socket_events import SocketEvents

    view = ConversationsView(lambda work: work())
    view.snapshot(talk("old"), 5)
    events = SocketEvents(view, None, None, None)
    received = []
    events.subscribe(received.append)
    events.receive("Removed", {"session": "ses_1", "sequence": 6})
    assert view.get("ses_1") is None
    assert received[0].removed
    assert view.snapshot(talk("stale"), 5) == (None, False)
    assert view.get("ses_1") is None

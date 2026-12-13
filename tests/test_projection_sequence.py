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


def test_two_screens_cannot_append_two_active_turns_to_one_conversation():
    from types import SimpleNamespace

    import pytest

    pytest.importorskip("gi")
    from thoth.engine import Question
    from thoth.way_in.service_questions import ServiceQuestions

    conversation = Conversation(session="ses_1")
    questions = ServiceQuestions(SimpleNamespace(), lambda *_: None, lambda _: None)
    questions._prepare(conversation, Question("first"), ("screen1", "token"))
    with pytest.raises(ValueError, match="Conversation is already working"):
        questions._prepare(conversation, Question("second"), ("screen2", "token"))
    assert [turn.question for turn in conversation.turns] == ["first"]


def test_a_streamed_word_that_follows_on_is_applied_to_the_screens_copy():
    from thoth.engine import Text
    from thoth.way_in.change import encode_change
    from thoth.way_in.socket_events import SocketEvents

    view = ConversationsView(lambda work: work())
    view.snapshot(talk("one"), 5)
    refetched = []
    events = SocketEvents(view, None, None, None, refetch=refetched.append)
    received = []
    events.subscribe(received.append)
    word = Text("ses_1", " two")
    events.receive("Changed", {"change": encode_change(word, 6), "snapshot": None})
    assert view.get("ses_1").turns[-1].answer == "one two"
    assert received == [word]
    assert refetched == []


def test_a_gap_in_the_streamed_words_fetches_the_whole_conversation_again():
    from thoth.engine import Text
    from thoth.way_in.change import encode_change
    from thoth.way_in.socket_events import SocketEvents

    view = ConversationsView(lambda work: work())
    view.snapshot(talk("one"), 5)
    refetched = []
    events = SocketEvents(view, None, None, None, refetch=refetched.append)
    received = []
    events.subscribe(received.append)
    words = encode_change(Text("ses_1", " three"), 7)
    events.receive("Changed", {"change": words, "snapshot": None})
    assert view.get("ses_1").turns[-1].answer == "one"
    assert received == []
    assert refetched == ["ses_1"]


def test_words_after_a_gap_fetch_the_conversation_once_until_it_comes():
    from thoth.engine import Text
    from thoth.way_in.change import encode_change
    from thoth.way_in.socket_events import SocketEvents

    view = ConversationsView(lambda work: work())
    view.snapshot(talk("one"), 5)
    refetched = []
    events = SocketEvents(view, None, None, None, refetch=refetched.append)
    for sequence in (7, 8, 9):
        word = encode_change(Text("ses_1", " more"), sequence)
        events.receive("Changed", {"change": word, "snapshot": None})
    assert refetched == ["ses_1"]
    events.refreshed("ses_1")
    word = encode_change(Text("ses_1", " later"), 12)
    events.receive("Changed", {"change": word, "snapshot": None})
    assert refetched == ["ses_1", "ses_1"]


def test_the_services_turn_takes_no_pictures_a_screen_only_claims():
    """Only Ask's report, from the store's own copies, may give the service's
    turn its pictures: a sender must not name a file for every Screen."""
    from pathlib import Path
    from types import SimpleNamespace

    import pytest

    pytest.importorskip("gi")
    from thoth.engine import Attachment, Question
    from thoth.way_in.service_questions import ServiceQuestions

    claimed = Attachment("a1", "image/png", "x.png", Path("/etc/shadow"), 4)
    conversation = Conversation(session="ses_1")
    questions = ServiceQuestions(SimpleNamespace(), lambda *_: None, lambda _: None)

    turn = questions._prepare(
        conversation, Question("what is this?", (), (claimed,)), ("screen1", "token")
    )

    assert turn.attachments == ()

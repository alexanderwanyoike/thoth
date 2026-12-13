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


def test_a_snapshot_before_sent_keeps_the_asking_screens_own_pictures():
    """#188's Tech Debt: the service's turn has no pictures until Sent, and its
    snapshot made the asking Screen's pictures vanish until then."""
    from pathlib import Path

    from thoth.engine import Attachment

    shot = Attachment("a1", "image/png", "shot.png", Path("/kept/a1"), 4)
    view = ConversationsView(lambda work: work())
    mine, _ = view.snapshot(talk("one"), 1)
    mine.asked("what is this?", (shot,))
    theirs = talk("one")
    theirs.asked("what is this?")

    after, _ = view.snapshot(theirs, 2)

    assert after.turns[-1].attachments == (shot,)


def test_a_snapshot_with_pictures_of_its_own_wins():
    from pathlib import Path

    from thoth.engine import Attachment

    unsent = Attachment("a1", "image/png", "shot.png", Path("/unsent/a1"), 4)
    kept = Attachment("a1", "image/png", "shot.png", Path("/kept/ses_1/a1"), 4)
    view = ConversationsView(lambda work: work())
    mine, _ = view.snapshot(talk("one"), 1)
    mine.asked("what is this?", (unsent,))
    theirs = talk("one")
    theirs.asked("what is this?", (kept,))

    after, _ = view.snapshot(theirs, 2)

    assert after.turns[-1].attachments == (kept,)


def _shot(where: str = "/kept/a1"):
    from pathlib import Path

    from thoth.engine import Attachment

    return Attachment("a1", "image/png", "shot.png", Path(where), 4)


def test_pictures_of_a_refused_question_do_not_go_to_the_same_words_sent_again():
    """Review of #193: the refused turn stays on the Screen only, so the
    service's turns are one fewer, and matching by place gave its pictures to
    the question sent again without them."""
    view = ConversationsView(lambda work: work())
    mine, _ = view.snapshot(Conversation(session="ses_1"), 1)
    mine.asked("what is this?", (_shot(),))
    mine.asked("what is this?")
    theirs = Conversation(session="ses_1")
    theirs.asked("what is this?")

    after, _ = view.snapshot(theirs, 2)

    assert after.turns[-1].attachments == ()


def test_pictures_are_not_kept_on_a_turn_the_service_has_sent_without_them():
    view = ConversationsView(lambda work: work())
    mine, _ = view.snapshot(talk("one"), 1)
    mine.asked("what is this?", (_shot(),))
    theirs = talk("one")
    theirs.asked("what is this?").message = "msg_2"

    after, _ = view.snapshot(theirs, 2)

    assert after.turns[-1].attachments == ()

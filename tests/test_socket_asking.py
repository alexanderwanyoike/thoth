from types import SimpleNamespace

import pytest

from thoth.conversations import Conversation, State
from thoth.engine import Question
from thoth.way_in.conversations_view import ConversationsView
from thoth.way_in.socket_asking import SocketAsking
from thoth.way_in.wire_value import decode_arguments


@pytest.mark.parametrize("sent", (True, False))
def test_asking_outcome_updates_the_current_turn_after_a_streamed_snapshot(
    sent,
) -> None:
    tokens = []

    def call(_method, params, *, timeout):
        assert timeout > 0
        tokens.append(decode_arguments(params)[-1])

    view = ConversationsView(lambda work: work())
    client = SocketAsking(SimpleNamespace(call=call), view)
    talk = Conversation()
    draft = talk.asked("hello")
    client.ask(talk, draft, Question(draft.question))
    token = tokens[0]
    client.changed({"token": token, "event": "opened", "session": "ses_1"})
    streamed = Conversation(session="ses_1")
    current = streamed.asked("hello")
    current.answer = "partial"
    view.keep(streamed)
    assert talk.turns[-1] is current
    if sent:
        client.changed({"token": token, "event": "sent", "message": "msg_1"})
        assert current.message == "msg_1"
    else:
        client.changed({"token": token, "event": "not_sent", "error": "refused"})
        assert current.state is State.FAILED
        assert current.error == "refused"


def test_a_failed_first_rpc_settles_the_unnamed_draft_without_retrying():
    from thoth.conversations import NotSent

    def refused(*_, **__):
        raise ConnectionError("Thoth is not reachable")

    view = ConversationsView(lambda work: work())
    client = SocketAsking(SimpleNamespace(call=refused), view)
    changes = []
    client.subscribe(changes.append)
    talk = Conversation()
    turn = talk.asked("hello")
    with pytest.raises(ConnectionError):
        client.ask(talk, turn, Question(turn.question))
    assert not talk.busy
    assert talk.session is None
    assert turn.state is State.FAILED
    assert "Delivery was not confirmed" in turn.error
    assert isinstance(changes[-1], NotSent)


def test_received_sent_report_wins_over_a_lost_rpc_reply():
    view = ConversationsView(lambda work: work())
    changes = []

    def accepted(_method, params, *, timeout):
        token = decode_arguments(params)[-1]
        client.changed({"token": token, "event": "opened", "session": "ses_1"})
        client.changed({"token": token, "event": "sent", "message": "msg_1"})
        raise ConnectionError("Reply lost")

    client = SocketAsking(SimpleNamespace(call=accepted), view)
    client.subscribe(changes.append)
    talk = Conversation()
    turn = talk.asked("hello")
    with pytest.raises(ConnectionError):
        client.ask(talk, turn, Question(turn.question))
    assert talk.session == "ses_1"
    assert turn.message == "msg_1"
    assert turn.state == State.WAITING
    assert turn.error == ""


@pytest.mark.parametrize(
    "attachments",
    (
        [1],
        [{"id": "a1"}],
        [{"id": "a1", "mime": "image/png", "name": "x", "path": None, "size": 4}],
        "x",
        [{"id": "a1", "mime": ["image/png"], "name": "x", "path": "/k", "size": 4}],
    ),
    ids=("not a map", "missing keys", "no path", "not a list", "a list mime"),
)
def test_a_sent_report_with_pictures_it_cannot_read_still_settles_the_turn(
    attachments,
) -> None:
    """The question went; a turn left sending would never be confirmed."""
    tokens = []

    def call(_method, params, *, timeout):
        tokens.append(decode_arguments(params)[-1])

    client = SocketAsking(SimpleNamespace(call=call), ConversationsView(lambda w: w()))
    talk = Conversation()
    turn = talk.asked("hello")
    client.ask(talk, turn, Question(turn.question))

    client.changed(
        {
            "token": tokens[0],
            "event": "sent",
            "message": "msg_1",
            "attachments": attachments,
        }
    )

    assert turn.message == "msg_1"
    assert turn.attachments == ()

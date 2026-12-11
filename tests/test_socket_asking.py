from types import SimpleNamespace

import pytest

from thoth.conversations import Conversation, State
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
    client.ask(talk, draft, ())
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
        client.ask(talk, turn, ())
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
        client.ask(talk, turn, ())
    assert talk.session == "ses_1"
    assert turn.message == "msg_1"
    assert turn.state == State.WAITING
    assert turn.error == ""


def test_a_draft_sends_the_model_chosen_for_it():
    from thoth.engine import ModelRef
    from thoth.way_in.wire_value import decode_value

    sent = []

    def call(method, *args, **_):
        sent.append((method, args))
        raise ConnectionError("stop after the call")

    chosen = ModelRef("anthropic", "claude-opus-5-5")
    client = SocketAsking(SimpleNamespace(call=call), ConversationsView(lambda w: w()))
    talk = Conversation()
    talk.model = chosen
    with pytest.raises(ConnectionError):
        client.ask(talk, talk.asked("hello"), ())
    method, (arguments,) = sent[0]
    assert method == "conversation.ask"
    assert decode_value(arguments["items"][2]) == chosen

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

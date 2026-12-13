import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from tests.gtk.test_engine_link import given
from tests.gtk.test_socket_transport import pump_until
from tests.same_copies import NO_SHOWN
from tests.test_harness import harness
from thoth.conversations import Hearing
from thoth.engine import Action, FormAsked, FormField, ToolRequested
from thoth.glib_loop import MainLoopReports
from thoth.permissions import Answer
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.remote_error import RemoteError
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_server import SocketServer
from thoth.way_in.wire_value import arguments


@pytest.mark.parametrize("card", ["approval", "form"])
def test_first_screen_to_answer_a_card_wins(tmp_path, card):
    subject, engine, _files = harness()
    reports = MainLoopReports()
    service = given(harness=subject, reports=reports).client
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda *_: False,
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    notifications = [[], []]
    peers = [
        RpcClient(
            path, lambda method, params, inbox=inbox: inbox.append((method, params))
        )
        for inbox in notifications
    ]
    entered, release = Event(), Event()
    method, args, closed = prepare(card, engine, entered, release)
    try:
        with ThreadPoolExecutor(max_workers=2) as worker:

            def call(work, *values):
                task = worker.submit(work, *values)
                assert pump_until(task.done)
                return task.result()

            for peer in peers:
                call(peer.start)
            call(
                peers[0].call,
                "conversation.ask",
                arguments(None, None, "question", (), (), "token"),
            )
            for peer in peers:
                call(peer.call, "screen.show", arguments("ses_1", True))
            hearing = Hearing(subject, reports, NO_SHOWN)
            if card == "approval":
                hearing.heard(ToolRequested("ses_1", "req", Action.COMMAND, ("ls",)))
            else:
                hearing.heard(
                    FormAsked(
                        "ses_1",
                        "req",
                        (FormField("name", "Name", "Name?", custom=True),),
                    )
                )
            assert pump_until(
                lambda: all(
                    any(name == "Changed" for name, _ in inbox)
                    for inbox in notifications
                )
            )
            race(
                worker, peers, (method, args, closed), (entered, release), notifications
            )
            assert (
                len(engine.replies if card == "approval" else engine.forms_answered)
                == 1
            )
    finally:
        for peer in peers:
            peer.close()
        server.close()


def prepare(card, engine, entered, release):
    if card == "approval":
        original = engine.reply

        def delay(*args):
            entered.set()
            assert release.wait(5)
            original(*args)

        engine.reply = delay
        return (
            "cards.answer_approval",
            arguments("ses_1", "req", Answer.ONCE, ""),
            "allowed",
        )
    original = engine.answer_form

    def delay_form(*args):
        entered.set()
        assert release.wait(5)
        return original(*args)

    engine.answer_form = delay_form
    return (
        "cards.answer_form",
        arguments("ses_1", "req", {"name": "Timer"}),
        "form_resolved",
    )


def race(worker, peers, route, timing, notifications):
    method, args, closed = route
    entered, release = timing
    first = worker.submit(peers[0].call, method, args)
    try:
        assert pump_until(entered.is_set)
        second = worker.submit(peers[1].call, method, args)
        assert pump_until(second.done)
        with pytest.raises(RemoteError, match="answered on another screen"):
            second.result()
    finally:
        release.set()
    assert pump_until(first.done)
    first.result()
    assert pump_until(
        lambda: all(
            any(
                name == "Changed" and payload["change"]["event"]["type"] == closed
                for name, payload in inbox
            )
            for inbox in notifications
        )
    )
    with pytest.raises(RemoteError, match="answered on another screen"):
        duplicate = worker.submit(peers[1].call, method, args)
        assert pump_until(duplicate.done)
        duplicate.result()

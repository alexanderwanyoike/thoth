import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from tests.gtk.test_socket_areas import fake_service
from tests.gtk.test_socket_transport import pump_until
from thoth.conversations import LiveConversations, Queued
from thoth.glib_loop import MainLoopReports
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_server import SocketServer
from thoth.way_in.wire_value import arguments


def test_queue_acknowledgements_belong_to_the_originating_screen(tmp_path):
    service, _ = fake_service()
    reports = MainLoopReports()
    reports.subscribe(LiveConversations().opened)
    service.subscribe_asking = reports.subscribe
    entered, release = Event(), Event()

    def queue(talk, question):
        text = question.text
        if text == "first":
            entered.set()
            assert release.wait(5)
        reports.report(Queued(talk, text + "-message", text))

    service.queue = queue
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, session, visible: service.screen.show(
            session, visible=visible
        ),
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    inboxes = [[], []]
    peers = [
        RpcClient(
            path,
            lambda name, data, inbox=inbox: (
                inbox.append(data) if name == "Asking" else None
            ),
        )
        for inbox in inboxes
    ]
    try:
        with ThreadPoolExecutor(max_workers=2) as worker:
            for peer in peers:
                start = worker.submit(peer.start)
                assert pump_until(start.done)
                start.result()
            first = worker.submit(
                peers[0].call,
                "conversation.queue",
                arguments("ses_1", "first", (), (), "token"),
            )
            try:
                assert pump_until(entered.is_set)
                second = worker.submit(
                    peers[1].call,
                    "conversation.queue",
                    arguments("ses_1", "second", (), (), "token"),
                )
                assert pump_until(lambda: server._pending == 2 or second.done())
                if second.done():
                    second.result()
                    assert pump_until(lambda: bool(inboxes[1]))
            finally:
                release.set()
            assert pump_until(lambda: first.done() and second.done())
            first.result()
            second.result()
            assert pump_until(lambda: all(inboxes))
            assert [inbox[0]["text"] for inbox in inboxes] == ["first", "second"]
    finally:
        for peer in peers:
            peer.close()
        server.close()

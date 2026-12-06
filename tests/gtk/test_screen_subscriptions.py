import os
from concurrent.futures import ThreadPoolExecutor

from tests.gtk.test_socket_areas import fake_service
from tests.gtk.test_socket_transport import pump_until
from thoth.conversations import LiveConversations, ScreenPresence
from thoth.engine import Text
from thoth.glib_loop import MainLoopReports
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_server import SocketServer
from thoth.way_in.wire_value import arguments


def test_screens_get_a_snapshot_then_ordered_changes_until_they_leave(tmp_path):
    path = tmp_path / "box.sock"
    service, _calls = fake_service()
    reports = MainLoopReports()
    live = LiveConversations()
    talk = service.conversation("ses_1")
    live.keep("ses_1", talk)
    reports.subscribe(live.apply)
    service.subscribe_changes = reports.subscribe
    presence = ScreenPresence()
    seen = []

    def show(screen, session, visible):
        presence.show(screen, session, visible=visible)
        seen.append((screen, session, visible))
        return False

    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=show,
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        connected=dispatch.connected,
        disconnected=dispatch.disconnected,
    )
    received = [[], [], []]
    peers = [
        RpcClient(
            path, lambda method, params, inbox=inbox: inbox.append((method, params))
        )
        for inbox in received
    ]

    def events(index, kind):
        return [params for method, params in received[index] if method == kind]

    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def rpc(work, *args):
                future = worker.submit(work, *args)
                assert pump_until(future.done)
                return future.result()

            for peer in peers:
                rpc(peer.start)
            first, second, _unused = peers
            rpc(first.call, "screen.show", arguments("ses_1", True))
            rpc(second.call, "screen.show", arguments("ses_1", False))
            assert pump_until(
                lambda: bool(events(0, "Snapshot")) and bool(events(1, "Snapshot"))
            )
            assert seen[0][0] != seen[1][0]
            assert presence.looking("ses_1")
            assert events(0, "Snapshot")[0]["snapshot"]["sequence"] == 0
            for word in ("one", " two", " three"):
                reports.deliver(Text("ses_1", word))
            assert pump_until(
                lambda: all(len(events(index, "Changed")) == 3 for index in (0, 1))
            )
            assert [
                record["change"]["sequence"] for record in events(0, "Changed")
            ] == [1, 2, 3]
            assert [
                record["change"]["sequence"] for record in events(1, "Changed")
            ] == [1, 2, 3]
            assert events(2, "Changed") == []
            assert received[0][0][0] == "Snapshot"

            rpc(first.call, "screen.show", arguments(None, False))
            assert not presence.looking("ses_1")
            reports.deliver(Text("ses_1", " four"))
            assert pump_until(lambda: len(events(1, "Changed")) == 4)
            assert len(events(0, "Changed")) == 3

            reconnect_and_leave(rpc, second, server, reports, (events, presence))
    finally:
        for peer in peers:
            peer.close()
        server.close()


def reconnect_and_leave(rpc, second, server, reports, observations):
    events, presence = observations
    second.close()
    assert pump_until(lambda: len(server._peers) == 2)
    rpc(second.start)
    rpc(second.call, "screen.show", arguments("ses_1", True))
    assert pump_until(lambda: len(events(1, "Snapshot")) == 2)
    snapshot = events(1, "Snapshot")[-1]["snapshot"]
    assert snapshot["sequence"] == 4
    assert snapshot["turns"][-1]["answer"] == "one two three four"
    reports.deliver(Text("ses_1", " five"))
    assert pump_until(lambda: len(events(1, "Changed")) == 5)
    assert events(1, "Changed")[-1]["change"]["sequence"] == 5
    assert presence.looking("ses_1")
    second.close()
    assert pump_until(lambda: not presence.looking("ses_1"))
    assert events(2, "Changed") == []

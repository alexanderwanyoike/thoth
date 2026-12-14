import os
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from tests.gtk.test_socket_areas import fake_service
from tests.gtk.test_socket_transport import pump_until
from thoth.conversations import LiveConversations, ScreenPresence
from thoth.engine import Text
from thoth.glib_loop import MainLoopReports, on_main_loop
from thoth.ui.engine_reactions import EngineReactions
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_client import SocketClient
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
        return visible and session is not None

    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=show,
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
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
            assert pump_until(lambda: bool(events(2, "HistoryChanged")))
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
            # A streamed word does not carry the whole Conversation again.
            assert all(record["snapshot"] is None for record in events(0, "Changed"))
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


def test_take_back_and_go_back_refresh_both_subscribers(tmp_path):
    from thoth.glib_loop import call_on_main_loop
    from thoth.programs import BackOutcome, WentBack

    service, _ = fake_service()
    talk = service.conversation("ses_1")
    talk.queued("msg", "waiting")

    def take_back(session, message):
        call_on_main_loop(lambda: talk.unqueued(message))

    def go_back(*_):
        call_on_main_loop(lambda: talk.turns.clear())
        return WentBack(BackOutcome.WENT_BACK, [])

    service.take_back, service.go_back = take_back, go_back
    service.delete = lambda _: None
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
    clients = [
        RpcClient(path, lambda name, data, inbox=inbox: inbox.append((name, data)))
        for inbox in inboxes
    ]
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def rpc(work, *args):
                future = worker.submit(work, *args)
                assert pump_until(future.done)
                return future.result()

            for client in clients:
                rpc(client.start)
                rpc(client.call, "screen.show", arguments("ses_1", True))
            rpc(clients[0].call, "conversation.take_back", arguments("ses_1", "msg"))
            assert pump_until(
                lambda: all(len(snapshots(inbox)) == 2 for inbox in inboxes)
            )
            assert snapshots(inboxes[1])[-1]["waiting"] == []
            assert snapshots(inboxes[1])[-1]["sequence"] == 1
            rpc(clients[0].call, "conversation.go_back", arguments("ses_1", "msg", 1))
            assert pump_until(lambda: len(snapshots(inboxes[1])) == 3)
            assert snapshots(inboxes[1])[-1]["turns"] == []
            assert snapshots(inboxes[1])[-1]["sequence"] == 2
            rpc(clients[0].call, "history.delete", arguments("ses_1"))
            assert pump_until(
                lambda: all(
                    any(name == "Removed" for name, _data in inbox) for inbox in inboxes
                )
            )
    finally:
        for client in clients:
            client.close()
        server.close()


def snapshots(inbox):
    return [data["snapshot"] for name, data in inbox if name == "Snapshot"]


def test_every_screen_hears_the_history_changed_after_a_project_changes(tmp_path):
    service, _ = fake_service()
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, _session, _visible: False,
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    inboxes = [[], []]
    clients = [
        RpcClient(path, lambda name, data, inbox=inbox: inbox.append((name, data)))
        for inbox in inboxes
    ]

    def history_changed(inbox):
        return [data for name, data in inbox if name == "HistoryChanged"]

    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def rpc(work, *args):
                future = worker.submit(work, *args)
                assert pump_until(future.done)
                return future.result()

            for client in clients:
                rpc(client.start)
            rpc(clients[0].call, "history.create_project", arguments("Timer", "/t"))
            assert pump_until(
                lambda: all(len(history_changed(inbox)) == 1 for inbox in inboxes)
            )
            rpc(clients[1].call, "history.remove_project", arguments("/t"))
            assert pump_until(
                lambda: all(len(history_changed(inbox)) == 2 for inbox in inboxes)
            )
            assert history_changed(inboxes[1])[-1] == {
                "type": "history_changed",
                "session": None,
            }
    finally:
        for client in clients:
            client.close()
        server.close()


def test_every_window_reloads_its_history_after_a_project_changes(tmp_path):
    service, _ = fake_service()
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, _session, _visible: False,
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    screens = [SocketClient(path, on_main_loop, home=tmp_path) for _ in range(2)]
    reloads = [[], []]
    for screen, reloaded in zip(screens, reloads, strict=True):
        window = SimpleNamespace(
            load_history=lambda reloaded=reloaded: reloaded.append(1)
        )
        screen.subscribe_changes(*EngineReactions(window).subscribers())
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def call(work, *args):
                future = worker.submit(work, *args)
                assert pump_until(future.done)
                return future.result()

            for screen in screens:
                call(screen.engine.start)
            call(screens[0].create_project, "Timer", "/t")
            assert pump_until(lambda: reloads == [[1], [1]])
    finally:
        for screen in screens:
            screen.close()
        server.close()

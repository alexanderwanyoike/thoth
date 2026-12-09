import os
import stat
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest
from osiris.platform import SubprocessRunner

from tests.gtk.test_background_service import wait_for
from tests.gtk.test_service_admin import admin_service, request
from tests.gtk.test_socket_transport import pump_until
from thoth.activity import Step
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.remote_error import RemoteError
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.rpc_message import VERSION
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_policy import SocketPolicy
from thoth.way_in.socket_server import SocketServer
from thoth.way_in.wire_value import arguments


def admin_of(snapshot):
    return snapshot["turns"][-1]["cards"]["admin"]


def test_service_listens_on_both_sockets_and_remote_cards_are_read_only(tmp_path):
    runner = SubprocessRunner(sink=lambda _: None)
    box, remote = [tmp_path / name for name in ("box.sock", "remote.sock")]
    reports = []
    local = RpcClient(box, lambda *_: None)
    away = RpcClient(remote, lambda method, data: reports.append((method, data)))
    with ThreadPoolExecutor(max_workers=1) as worker:
        service = worker.submit(
            runner.capture,
            sys.executable,
            "-m",
            "tests.screen_socket_fixture",
            str(tmp_path),
        )
        try:
            assert wait_for(lambda: started(local))
            assert wait_for(lambda: started(away))
            assert stat.S_IMODE(box.stat().st_mode) == 0o600
            assert stat.S_IMODE(remote.stat().st_mode) == 0o600
            assert (
                away.call("Hello", {"version": VERSION, "on_box": True})["on_box"]
                is False
            )
            assert (
                local.call("Hello", {"version": VERSION, "on_box": False})["on_box"]
                is True
            )
            args = arguments("ses_1")
            near = local.call("history.conversation", args)
            far = away.call("history.conversation", args)
            assert admin_of(near)["type"] == "admin"
            assert admin_of(far) == {
                "type": "approve_on_box",
                "message": "Approve on the box",
                "minutes_left": 5,
            }
            away.call("screen.show", arguments("ses_1", True))
            assert wait_for(lambda: bool(reports))
            shown = next(
                data["snapshot"] for method, data in reports if method == "Snapshot"
            )
            assert admin_of(shown) == admin_of(far)
            assert away.call("history.load_history", arguments()) == local.call(
                "history.load_history", arguments()
            )
            with pytest.raises(RemoteError, match="Approve on the box"):
                away.call(
                    "cards.answer_admin",
                    arguments("ses_1", "synthetic-only", "fixture-admin"),
                )
            assert admin_of(local.call("history.conversation", args)) == admin_of(near)
        finally:
            local.close()
            away.close()
            (tmp_path / "stop").touch()
        assert service.result(timeout=8) == "The fake service exited."
        assert not box.exists() and not remote.exists()


def started(client):
    try:
        client.start()
    except OSError:
        return False
    return True


def test_remote_subscriber_receives_only_the_redacted_admin_card(tmp_path):
    state = admin_service(lambda: 100.0)
    state.talk.turns[-1].steps.append(Step("read", ("file",), input=ORDINARY_INPUT))
    servers = []

    def emit(method, params, scope):
        for server in servers:
            server.notify(method, params, scope=scope)

    dispatch = SocketDispatch(state.service, emit, presence=lambda *_: False)
    lifecycle = PeerLifecycle(dispatch.connected, dispatch.disconnected)
    box, remote = [tmp_path / name for name in ("box.sock", "remote.sock")]
    servers.append(SocketServer(box, os.getuid(), dispatch.call, lifecycle=lifecycle))
    servers.append(
        SocketServer(
            remote,
            os.getuid(),
            dispatch.call,
            lifecycle=lifecycle,
            policy=SocketPolicy(on_box=False),
        )
    )
    inboxes = [[], []]
    peers = [
        RpcClient(path, lambda method, data, inbox=inbox: inbox.append((method, data)))
        for path, inbox in zip((box, remote), inboxes, strict=True)
    ]
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def rpc(work, *args):
                future = worker.submit(work, *args)
                assert pump_until(future.done)
                return future.result()

            for peer in peers:
                rpc(peer.start)
                rpc(peer.call, "screen.show", arguments("ses_1", True))
            request(state)
            assert pump_until(
                lambda: all(changed(inbox, "admin_opened") for inbox in inboxes)
            )
            opened = [changed(inbox, "admin_opened")[0] for inbox in inboxes]
            assert opened[0]["change"]["event"]["request"]["type"] == "admin"
            redacted = opened[1]["change"]["event"]["request"]
            assert redacted["type"] == "approve_on_box"
            assert set(redacted) == {"type", "message", "minutes_left"}
            assert admin_of(opened[1]["snapshot"]) == redacted
            assert_other_data_is_unchanged(
                rpc, peers[1], opened[1]["snapshot"], redacted
            )
            request_id = opened[0]["change"]["event"]["request"]["request_id"]
            args = arguments("ses_1", None, request_id)
            with pytest.raises(RemoteError, match="Approve on the box"):
                rpc(peers[1].call, "cards.answer_admin", args)
            assert state.call.denied == 0
            rpc(peers[0].call, "cards.answer_admin", args)
            assert state.call.denied == 1
            assert pump_until(
                lambda: all(changed(inbox, "admin_closed") for inbox in inboxes)
            )
    finally:
        for peer in peers:
            peer.close()
        for server in servers:
            server.close()
        state.lifecycle.close()


ORDINARY_INPUT = {"type": "admin", "expires_at": 120.0, "value": "ordinary tool input"}


def assert_other_data_is_unchanged(rpc, peer, snapshot, redacted):
    direct = rpc(peer.call, "history.conversation", arguments("ses_1"))
    opened = rpc(peer.call, "history.open_past", arguments("ses_1"))
    live = rpc(peer.call, "screen.live", arguments())["items"]["ses_1"]
    for form in (snapshot, direct, opened, live):
        assert form["turns"][-1]["steps"][0]["input"] == ORDINARY_INPUT
        assert admin_of(form) == redacted


def changed(inbox, event):
    return [
        data
        for method, data in inbox
        if method == "Changed" and data["change"]["event"]["type"] == event
    ]


def test_a_live_remote_socket_is_not_replaced_and_box_listener_is_cleaned(tmp_path):
    import socket

    from tests.gtk.test_socket_areas import fake_service
    from thoth.bootstrap.socket_listeners import SocketListeners

    service, _calls = fake_service()
    box, remote = [tmp_path / name for name in ("box.sock", "remote.sock")]
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as existing:
        existing.bind(str(remote))
        existing.listen()
        with pytest.raises(OSError):
            SocketListeners(service, box, os.getuid(), lambda *_: False)
        assert remote.exists()
        assert not box.exists()


def test_only_a_newer_screen_on_the_box_lets_the_old_service_restart(
    tmp_path, monkeypatch
):
    """A linked device, or anything else that reaches the remote socket, must
    not restart the service under a card the person's own Screen can answer."""
    from tests.gtk.test_socket_areas import fake_service
    from thoth.bootstrap.socket_listeners import SocketListeners
    from thoth.way_in import rpc_client

    service, _ = fake_service()
    newer: list[bool] = []
    listeners = SocketListeners(
        service,
        tmp_path / "box.sock",
        os.getuid(),
        lambda *_: False,
        on_newer_screen=lambda: newer.append(True),
    )
    monkeypatch.setattr(rpc_client, "VERSION", VERSION + 1)
    try:
        for name, expected in (("remote.sock", []), ("box.sock", [True])):
            peer = RpcClient(tmp_path / name, lambda *_: None)
            with ThreadPoolExecutor(max_workers=1) as worker:
                hello = worker.submit(peer.start)
                assert pump_until(hello.done)
                with pytest.raises(RemoteError):
                    hello.result()
            peer.close()
            assert newer == expected
    finally:
        listeners.close()

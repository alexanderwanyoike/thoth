import os
from concurrent.futures import ThreadPoolExecutor

from tests.gtk.test_socket_transport import pump_until
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.rpc_message import RpcFailure
from thoth.way_in.socket_server import SocketServer


def test_the_rpc_client_matches_replies_and_receives_notifications(tmp_path) -> None:
    path = tmp_path / "box.sock"
    calls, notifications = [], []

    def dispatch(_screen, method, params):
        calls.append((method, params))
        return {"type": "echo", "text": params["text"]}

    server = SocketServer(path, os.getuid(), dispatch)
    rpc = RpcClient(path, lambda method, params: notifications.append((method, params)))
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            opened = worker.submit(rpc.start)
            assert pump_until(opened.done)
            opened.result()
            reply = worker.submit(rpc.call, "Echo", {"text": "hello"})
            assert pump_until(reply.done)
            assert reply.result() == {"type": "echo", "text": "hello"}
            assert calls == [("Echo", {"text": "hello"})]
            server.notify("Changed", {"sequence": 7})
            assert pump_until(lambda: bool(notifications))
            assert notifications == [("Changed", {"sequence": 7})]
    finally:
        rpc.close()
        server.close()


def test_the_rpc_client_reports_the_remote_error(tmp_path) -> None:
    import pytest

    from thoth.way_in.rpc_client import RemoteError

    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: RpcFailure(-32601, "Unknown"))
    rpc = RpcClient(path, lambda *_: None)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            opened = worker.submit(rpc.start)
            assert pump_until(opened.done)
            opened.result()
            failed = worker.submit(rpc.call, "Missing", {})
            assert pump_until(failed.done)
            with pytest.raises(RemoteError, match="Unknown") as failure:
                failed.result()
            assert failure.value.code == -32601
    finally:
        rpc.close()
        server.close()


def test_the_rpc_client_reports_that_the_service_cannot_be_reached(tmp_path) -> None:
    import pytest

    rpc = RpcClient(tmp_path / "absent.sock", lambda *_: None)
    with pytest.raises(OSError):
        rpc.start()
    with pytest.raises(ConnectionError, match="not reachable"):
        rpc.call("List", {})


def test_the_rpc_client_wakes_a_pending_call_when_the_socket_closes(tmp_path) -> None:
    import pytest

    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: None)
    rpc = RpcClient(path, lambda *_: None)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            opened = worker.submit(rpc.start)
            assert pump_until(opened.done)
            opened.result()
            waiting = worker.submit(rpc.call, "List", {})
            import time

            until = time.monotonic() + 3
            while not rpc._pending and time.monotonic() < until:
                time.sleep(0.005)
            assert rpc._pending
            server.close()
            assert pump_until(waiting.done)
            with pytest.raises(ConnectionError, match="not reachable"):
                waiting.result()
    finally:
        rpc.close()
        server.close()


def test_a_stalled_peer_cannot_block_a_client_write_past_its_deadline(
    tmp_path,
) -> None:
    import socket
    from threading import Timer

    import pytest

    outgoing, stalled = socket.socketpair()
    outgoing.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
    rpc = RpcClient(tmp_path / "box.sock", lambda *_: None)
    rpc._socket = outgoing
    rpc._ready = True
    stop = Timer(0.5, stalled.close)
    stop.start()
    try:
        with pytest.raises(TimeoutError):
            rpc.call("List", {"text": "a" * 200_000}, timeout=0.05)
        assert rpc._socket is None
    finally:
        stop.cancel()
        rpc.close()
        stalled.close()


def test_deferred_reports_from_a_closed_socket_do_not_reach_the_new_screen(tmp_path):
    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: None)
    queued, seen = [], []
    rpc = RpcClient(path, lambda method, data: seen.append(data), deliver=queued.append)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def start():
                opened = worker.submit(rpc.start)
                assert pump_until(opened.done)
                opened.result()

            start()
            server.notify("Changed", {"sequence": 10})
            assert pump_until(lambda: len(queued) == 1)
            rpc.close()
            assert pump_until(lambda: not server._peers)
            start()
            server.notify("Changed", {"sequence": 0})
            assert pump_until(lambda: len(queued) == 2)
            for deliver in queued:
                deliver()
            assert seen == [{"sequence": 0}]
    finally:
        rpc.close()
        server.close()

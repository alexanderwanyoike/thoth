import json
import os
import socket
import stat
import time
from collections.abc import Callable
from pathlib import Path

from gi.repository import GLib

from thoth.way_in.rpc_message import RpcFailure
from thoth.way_in.socket_server import SocketServer


def pump_until(check: Callable[[], bool]) -> bool:
    until = time.monotonic() + 3
    context = GLib.MainContext.default()
    while time.monotonic() < until:
        while context.pending():
            context.iteration(False)
        if check():
            return True
        time.sleep(0.005)
    return False


def receive(peer: socket.socket) -> dict[str, object]:
    data = bytearray()

    def received():
        try:
            chunk = peer.recv(65536)
        except BlockingIOError:
            return False
        data.extend(chunk)
        return b"\n" in data

    assert pump_until(received)
    return json.loads(data)


def call(peer: socket.socket, method: str, params: dict, n: int = 1):
    peer.sendall(
        (
            json.dumps({"jsonrpc": "2.0", "id": n, "method": method, "params": params})
            + "\n"
        ).encode()
    )
    return receive(peer)


def connect(path: Path) -> socket.socket:
    peer = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    peer.connect(str(path))
    peer.setblocking(False)
    return peer


def test_authenticated_hello_calls_and_notifications_on_the_glib_loop(tmp_path) -> None:
    path = tmp_path / "harness" / "box.sock"
    methods = []

    def dispatch(method, params):
        methods.append((method, params))
        return {"type": "conversations", "items": []}

    server = SocketServer(path, os.getuid(), dispatch)
    try:
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        with connect(path) as peer:
            response = call(peer, "List", {})
            assert response["error"]["code"] == -32002
            assert methods == []
            assert call(peer, "Hello", {"version": 1, "on_box": True}) == {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {"type": "hello", "version": 1, "on_box": True},
            }
            assert call(peer, "List", {}, 2) == {
                "jsonrpc": "2.0",
                "id": 2,
                "result": {"type": "conversations", "items": []},
            }
            assert methods == [("List", {})]
            server.notify("Changed", {"type": "change", "sequence": 1})
            assert receive(peer) == {
                "jsonrpc": "2.0",
                "method": "Changed",
                "params": {"type": "change", "sequence": 1},
            }
    finally:
        server.close()
    assert not path.exists()


def test_a_version_mismatch_is_an_error_and_does_not_open_the_way_in(tmp_path) -> None:
    path = tmp_path / "box.sock"
    server = SocketServer(
        path, os.getuid(), lambda *_: RpcFailure(-32601, "Unknown method")
    )
    try:
        with connect(path) as peer:
            assert call(peer, "Hello", {"version": 99})["error"]["code"] == -32001
            assert call(peer, "List", {})["error"]["code"] == -32002
    finally:
        server.close()


def test_a_peer_with_a_different_uid_is_refused(tmp_path) -> None:
    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid() + 1, lambda *_: None)
    try:
        with connect(path) as peer:

            def closed():
                try:
                    return peer.recv(1) == b""
                except BlockingIOError:
                    return False

            assert pump_until(closed)
    finally:
        server.close()

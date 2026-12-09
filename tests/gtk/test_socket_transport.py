import json
import os
import socket
import stat
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from gi.repository import GLib

from thoth.way_in.rpc_message import VERSION, RpcFailure
from thoth.way_in.socket_policy import SocketPolicy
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

    def dispatch(_screen, method, params):
        methods.append((method, params))
        return {"type": "conversations", "items": []}

    server = SocketServer(path, os.getuid(), dispatch)
    try:
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        with connect(path) as peer:
            response = call(peer, "List", {})
            assert response["error"]["code"] == -32002
            assert methods == []
            assert call(peer, "Hello", {"version": VERSION, "on_box": True}) == {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {"type": "hello", "version": VERSION, "on_box": True},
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


def test_a_request_can_arrive_in_more_than_one_read(tmp_path) -> None:
    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: None)
    try:
        with connect(path) as peer:
            peer.sendall(b'{"jsonrpc":"2.0","id":1,')
            assert pump_until(
                lambda: (
                    bool(server._peers)
                    and next(iter(server._peers.values()))._input
                    == b'{"jsonrpc":"2.0","id":1,'
                )
            )
            peer.sendall(
                (
                    '"method":"Hello","params":{"version":' + str(VERSION) + "}}\n"
                ).encode()
            )
            assert receive(peer)["result"] == {
                "type": "hello",
                "version": VERSION,
                "on_box": True,
            }
    finally:
        server.close()


def test_socket_server_preserves_an_existing_file(tmp_path) -> None:
    path = tmp_path / "box.sock"
    path.write_text("an existing file")
    with pytest.raises(OSError):
        SocketServer(path, os.getuid(), lambda *_: None)
    assert path.read_text() == "an existing file"


@pytest.mark.parametrize("terminator", (b"", b"\n"))
def test_the_server_closes_a_connection_with_an_excessively_long_line(
    tmp_path, monkeypatch, terminator
) -> None:
    monkeypatch.setattr("thoth.way_in.socket_peer.MAX_LINE", 128)
    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: None)
    try:
        with connect(path) as peer:
            peer.sendall(b"a" * 129 + terminator)

            def closed():
                try:
                    return peer.recv(1) == b""
                except BlockingIOError:
                    return False

            assert pump_until(closed)
    finally:
        server.close()


def test_peer_closing_releases_the_server_connection(tmp_path) -> None:
    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: None)
    try:
        with connect(path) as peer:
            call(peer, "Hello", {"version": VERSION})
            assert len(server._peers) == 1
        assert pump_until(lambda: not server._peers)
    finally:
        server.close()


def test_the_server_closes_a_peer_when_its_output_buffer_is_full(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: None)
    try:
        with connect(path) as peer:
            call(peer, "Hello", {"version": VERSION})
            monkeypatch.setattr("thoth.way_in.socket_peer.MAX_OUTPUT", 128)
            server.notify("Changed", {"text": "a" * 129})
            assert not server._peers
    finally:
        server.close()


def test_a_reply_that_cannot_be_serialized_closes_only_its_peer(tmp_path) -> None:
    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: object())
    try:
        with connect(path) as peer:
            call(peer, "Hello", {"version": VERSION})
            peer.sendall(b'{"jsonrpc":"2.0","id":2,"method":"List"}\n')
            assert pump_until(lambda: not server._peers)
        with connect(path) as other:
            assert (
                call(other, "Hello", {"version": VERSION})["result"]["version"]
                == VERSION
            )
    finally:
        server.close()


def test_a_failed_setup_after_bind_removes_only_its_socket(
    tmp_path, monkeypatch
) -> None:
    path = tmp_path / "box.sock"

    def cannot_chmod(*_args):
        raise OSError("failed chmod")

    monkeypatch.setattr(Path, "chmod", cannot_chmod)
    with pytest.raises(OSError, match="failed chmod"):
        SocketServer(path, os.getuid(), lambda *_: None)
    assert not path.exists()


def test_closing_does_not_remove_a_replacement_file(tmp_path) -> None:
    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: None)
    path.unlink()
    path.write_text("other file")
    server.close()
    server.close()
    assert path.read_text() == "other file"


def test_close_forgets_ownership_when_the_path_is_already_missing(tmp_path) -> None:
    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: None)
    path.unlink()
    server.close()
    assert server._identity is None


def test_a_slow_call_does_not_block_another_socket_hello(tmp_path) -> None:
    from threading import Event

    entered, completed, release = Event(), Event(), Event()

    def slow(*_args):
        entered.set()
        release.wait(timeout=1)
        completed.set()
        return

    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), slow)
    try:
        with connect(path) as first:
            call(first, "Hello", {"version": VERSION})
            first.sendall(b'{"jsonrpc":"2.0","id":2,"method":"Slow"}\n')
            assert pump_until(entered.is_set)
            with connect(path) as second:
                assert (
                    call(second, "Hello", {"version": VERSION})["result"]["version"]
                    == VERSION
                )
                assert not completed.is_set()
            release.set()
            assert receive(first)["result"] is None
    finally:
        release.set()
        server.close()


def test_pending_work_survives_disconnection(tmp_path):
    from threading import Event

    started, release = Event(), Event()

    def dispatch(*_):
        started.set()
        assert release.wait(5)
        return

    path = tmp_path / "box.sock"
    server = SocketServer(path, os.getuid(), dispatch)
    try:
        with connect(path) as peer:
            call(peer, "Hello", {"version": VERSION})
            peer.sendall(b'{"jsonrpc":"2.0","id":2,"method":"Work","params":{}}\n')
            assert pump_until(started.is_set)
            assert server.pending()
        assert pump_until(lambda: not server._peers)
        assert server.pending()
        release.set()
        assert pump_until(lambda: not server.pending())
    finally:
        release.set()
        server.close()


def test_a_peer_that_half_closes_still_gets_its_replies(tmp_path) -> None:
    """A script that sends and then shuts its writing side, as nc -N does."""
    path = tmp_path / "harness" / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: {"type": "ok"})
    try:
        with connect(path) as peer:
            hello = {"version": VERSION, "on_box": True}
            peer.sendall(
                b"".join(
                    (
                        json.dumps(
                            {"jsonrpc": "2.0", "id": n, "method": m, "params": p}
                        )
                        + "\n"
                    ).encode()
                    for n, m, p in ((1, "Hello", hello), (2, "List", {}))
                )
            )
            peer.shutdown(socket.SHUT_WR)
            data = bytearray()

            def ended() -> bool:
                try:
                    chunk = peer.recv(65536)
                except BlockingIOError:
                    return False
                data.extend(chunk)
                return not chunk

            assert pump_until(ended)
            replies = [json.loads(line) for line in data.splitlines()]
            assert [each["id"] for each in replies] == [1, 2]
            assert replies[1]["result"] == {"type": "ok"}
    finally:
        server.close()


def test_a_notification_from_a_peer_gets_no_reply(tmp_path) -> None:
    """JSON-RPC 2.0: the server must not reply to a notification."""
    path = tmp_path / "harness" / "box.sock"
    server = SocketServer(path, os.getuid(), lambda *_: {"type": "ok"})
    try:
        with connect(path) as peer:
            call(peer, "Hello", {"version": VERSION, "on_box": True})
            peer.sendall(b'{"jsonrpc": "2.0", "method": "List", "params": {}}\n')
            assert call(peer, "List", {}, 7)["id"] == 7
    finally:
        server.close()


def test_an_existing_socket_folder_is_made_private(tmp_path) -> None:
    folder = tmp_path / "harness"
    folder.mkdir(mode=0o755)
    folder.chmod(0o755)
    server = SocketServer(folder / "box.sock", os.getuid(), lambda *_: None)
    try:
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    finally:
        server.close()


def test_calls_that_run_on_the_main_loop_run_in_the_order_sent(tmp_path) -> None:
    """screen.show(s, False) then screen.show(s, True) must not swap, or the
    service thinks the person cannot see the Conversation they read."""
    path = tmp_path / "harness" / "box.sock"
    seen: list[object] = []

    def dispatch(_screen, method, params):
        if params.get("visible") is False:
            time.sleep(0.05)
        seen.append(params.get("visible"))
        return True

    server = SocketServer(
        path,
        os.getuid(),
        dispatch,
        policy=SocketPolicy(in_order=frozenset({"screen.show"})),
    )
    try:
        with connect(path) as peer:
            call(peer, "Hello", {"version": VERSION, "on_box": True})
            peer.sendall(
                b"".join(
                    (
                        json.dumps(
                            {
                                "jsonrpc": "2.0",
                                "id": n,
                                "method": "screen.show",
                                "params": {"visible": visible},
                            }
                        )
                        + "\n"
                    ).encode()
                    for n, visible in ((2, False), (3, True))
                )
            )
            assert pump_until(lambda: len(seen) == 2)
            assert seen == [False, True]
    finally:
        server.close()

import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.gtk.test_service_admin import admin_service, request
from tests.gtk.test_socket_transport import pump_until
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.remote_error import RemoteError
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_server import SocketServer
from thoth.way_in.wire_value import arguments


def test_a_previous_admin_request_cannot_answer_the_next_one(tmp_path):
    state = admin_service(lambda: 100.0)
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        state.service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda *_: False,
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    first, second = [RpcClient(path, lambda *_: None) for _ in range(2)]
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:

            def rpc(work, *args):
                result = worker.submit(work, *args)
                assert pump_until(result.done)
                return result.result()

            for peer in (first, second):
                rpc(peer.start)
                rpc(peer.call, "screen.show", arguments("ses_1", True))
            request(state)
            initial = current_admin(rpc, first)
            assert initial["request_id"]
            rpc(
                first.call,
                "cards.answer_admin",
                arguments("ses_1", None, initial["request_id"]),
            )
            with pytest.raises(RemoteError, match="answered on another screen"):
                rpc(
                    second.call,
                    "cards.answer_admin",
                    arguments("ses_1", None, initial["request_id"]),
                )
            request(state)
            replacement = current_admin(rpc, second)
            assert replacement["request_id"] != initial["request_id"]
            with pytest.raises(RemoteError, match="answered on another screen"):
                rpc(
                    second.call,
                    "cards.answer_admin",
                    arguments("ses_1", None, initial["request_id"]),
                )
            assert current_admin(rpc, first) == replacement
            rpc(
                second.call,
                "cards.answer_admin",
                arguments("ses_1", None, replacement["request_id"]),
            )
            assert state.talk.turns[-1].admin is None
    finally:
        first.close()
        second.close()
        server.close()
        state.lifecycle.close()


def current_admin(rpc, peer):
    return rpc(peer.call, "history.conversation", arguments("ses_1"))["turns"][-1][
        "cards"
    ]["admin"]

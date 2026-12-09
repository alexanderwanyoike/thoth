from collections.abc import Callable
from pathlib import Path

from thoth.way_in import Client
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.rpc_message import Message
from thoth.way_in.screen_subscriptions import Presence
from thoth.way_in.socket_dispatch import OWNER_CALLS, SocketDispatch
from thoth.way_in.socket_path import clear_stale_socket
from thoth.way_in.socket_policy import SocketPolicy
from thoth.way_in.socket_server import SocketServer


class SocketListeners:
    def __init__(
        self,
        client: Client,
        box: Path,
        uid: int,
        presence: Presence,
        *,
        on_newer_screen: Callable[[], None] = lambda: None,
    ) -> None:
        self._listeners: list[SocketServer] = []
        dispatch = SocketDispatch(client, self._emit, presence=presence)
        lifecycle = PeerLifecycle(dispatch.connected, dispatch.disconnected)
        try:
            for path, on_box in ((box, True), (box.with_name("remote.sock"), False)):
                clear_stale_socket(path, uid)
                self._listeners.append(
                    SocketServer(
                        path,
                        uid,
                        dispatch.call,
                        lifecycle=lifecycle,
                        policy=SocketPolicy(
                            on_box=on_box,
                            in_order=OWNER_CALLS,
                            # Only the person's own Screens count.
                            on_newer_screen=on_newer_screen if on_box else lambda: None,
                        ),
                    )
                )
        except OSError:
            self.close()
            raise

    def _emit(self, method: str, params: Message, scope: frozenset[str] | None) -> None:
        for server in self._listeners:
            server.notify(method, params, scope=scope)

    def pending(self) -> bool:
        return any(server.pending() for server in self._listeners)

    def close(self) -> None:
        for server in self._listeners:
            server.close()

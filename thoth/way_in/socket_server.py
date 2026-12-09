import socket
import struct
from collections.abc import Callable
from pathlib import Path
from uuid import uuid4

from gi.repository import GLib, GLibUnix

from thoth.way_in.peer_lifecycle import NO_PEER_EVENTS, PeerLifecycle
from thoth.way_in.rpc_message import Message, notification
from thoth.way_in.rpc_session import RpcSession
from thoth.way_in.socket_peer import SocketPeer
from thoth.way_in.socket_policy import BOX, SocketPolicy


def peer_uid(connection: socket.socket) -> int:
    credentials = connection.getsockopt(
        socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("iII")
    )
    _pid, uid, _gid = struct.unpack("iII", credentials)
    return int(uid)


class SocketServer:
    def __init__(
        self,
        path: Path,
        uid: int,
        dispatch: Callable[[str, str, Message], object],
        *,
        lifecycle: PeerLifecycle = NO_PEER_EVENTS,
        policy: SocketPolicy = BOX,
    ) -> None:
        self._path = path
        self._uid = uid
        self._dispatch = dispatch
        self._policy = policy
        self._connected = lifecycle.connected
        self._disconnected = lifecycle.disconnected
        self._peers: dict[str, SocketPeer] = {}
        self._pending = 0
        self._identity: tuple[int, int] | None = None
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # mkdir leaves an existing folder's mode as it was.
        path.parent.chmod(0o700)
        self._listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            self._listener.bind(str(path))
            info = path.lstat()
            self._identity = (info.st_dev, info.st_ino)
            path.chmod(0o600)
            self._listener.listen()
            self._listener.setblocking(False)
        except OSError:
            self._listener.close()
            self._unlink()
            raise
        self._source = GLibUnix.fd_add_full(
            GLib.PRIORITY_DEFAULT,
            self._listener.fileno(),
            GLib.IOCondition.IN,
            self._incoming,
        )

    def _incoming(self, _fd: int, _condition: object) -> bool:
        try:
            connection, _ = self._listener.accept()
        except BlockingIOError:
            return True
        try:
            if peer_uid(connection) == self._uid:
                connection.setblocking(False)
                screen = uuid4().hex
                peer = SocketPeer(
                    connection,
                    RpcSession(
                        lambda method, params: self._dispatch(screen, method, params),
                        on_box=self._policy.on_box,
                        in_order=self._policy.in_order,
                    ),
                    lambda _: self._closed(screen),
                    self._started,
                    self._finished,
                )
                self._peers[screen] = peer
                self._connected(screen)
                return True
        except OSError:
            pass
        connection.close()
        return True

    def _closed(self, screen: str) -> None:
        self._peers.pop(screen, None)
        self._disconnected(screen)

    def _started(self) -> None:
        self._pending += 1

    def _finished(self) -> None:
        self._pending -= 1

    def pending(self) -> bool:
        return self._pending > 0

    def notify(
        self, method: str, params: Message, *, scope: frozenset[str] | None = None
    ) -> None:
        for screen, peer in tuple(self._peers.items()):
            if peer.session.ready and (scope is None or screen in scope):
                peer.send(notification(method, params))

    def close(self) -> None:
        for peer in tuple(self._peers.values()):
            peer.close()
        if self._source:
            GLib.source_remove(self._source)
            self._source = 0
        self._listener.close()
        self._unlink()

    def _unlink(self) -> None:
        identity, self._identity = self._identity, None
        if identity is None:
            return
        try:
            info = self._path.lstat()
        except FileNotFoundError:
            return
        if (info.st_dev, info.st_ino) == identity:
            self._path.unlink(missing_ok=True)

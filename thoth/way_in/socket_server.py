import socket
import struct
from pathlib import Path

from gi.repository import GLib, GLibUnix

from thoth.way_in.rpc_message import Message, notification
from thoth.way_in.rpc_session import Dispatch, RpcSession
from thoth.way_in.socket_peer import SocketPeer


def peer_uid(connection: socket.socket) -> int:
    credentials = connection.getsockopt(
        socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("iII")
    )
    _pid, uid, _gid = struct.unpack("iII", credentials)
    return int(uid)


class SocketServer:
    def __init__(self, path: Path, uid: int, dispatch: Dispatch) -> None:
        self._path = path
        self._uid = uid
        self._dispatch = dispatch
        self._peers: set[SocketPeer] = set()
        self._pending = 0
        self._identity: tuple[int, int] | None = None
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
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
                peer = SocketPeer(
                    connection,
                    RpcSession(self._dispatch),
                    self._peers.discard,
                    self._started,
                    self._finished,
                )
                self._peers.add(peer)
                return True
        except OSError:
            pass
        connection.close()
        return True

    def _started(self) -> None:
        self._pending += 1

    def _finished(self) -> None:
        self._pending -= 1

    def pending(self) -> bool:
        return self._pending > 0

    def notify(self, method: str, params: Message) -> None:
        for peer in tuple(self._peers):
            if peer.session.ready:
                peer.send(notification(method, params))

    def close(self) -> None:
        for peer in tuple(self._peers):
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

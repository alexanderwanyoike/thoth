import json
import socket
import time
from collections.abc import Callable
from concurrent.futures import Future
from contextlib import suppress
from pathlib import Path
from threading import Event, Lock, Thread

from thoth.way_in.remote_error import RemoteError as RemoteError
from thoth.way_in.rpc_message import VERSION, Message, line_of
from thoth.way_in.socket_write import write_before

MAX_REPLY = 32 * 1024 * 1024
CALL_TIMEOUT = 30


class RpcClient:
    def __init__(
        self,
        path: Path,
        notify: Callable[[str, Message], None],
        *,
        deliver: Callable[[Callable[[], None]], None] = lambda work: work(),
    ) -> None:
        self._path = path
        self._notify = notify
        self._deliver = deliver
        self._lock = Lock()
        self._write_lock = Lock()
        self._socket: socket.socket | None = None
        self._pending: dict[int, Future[object]] = {}
        self._next = 0
        self._ready = False
        self._closed = Event()
        self._closed.set()

    def start(self) -> None:
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            connection.connect(str(self._path))
        except OSError:
            connection.close()
            raise
        with self._lock:
            self._socket = connection
            self._ready = False
            self._closed.clear()
        Thread(target=self._read, args=(connection,), daemon=True).start()
        try:
            self.call("Hello", {"version": VERSION, "on_box": True})
            with self._lock:
                if self._socket is not connection:
                    raise ConnectionError("Thoth is not reachable")
                self._ready = True
        except Exception:
            self.close()
            raise

    def wait_lost(self, timeout: float | None = None) -> bool:
        return self._closed.wait(timeout)

    def call(
        self, method: str, params: Message, *, timeout: float = CALL_TIMEOUT
    ) -> object:
        deadline = time.monotonic() + timeout
        with self._lock:
            connection = self._socket
            if connection is None or (method != "Hello" and not self._ready):
                raise ConnectionError("Thoth is not reachable")
            self._next += 1
            request_id = self._next
            response: Future[object] = Future()
            self._pending[request_id] = response
        try:
            line = line_of(
                {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
            )
            self._write(connection, line, deadline)
            return response.result(timeout=max(0, deadline - time.monotonic()))
        finally:
            with self._lock:
                self._pending.pop(request_id, None)

    def _write(self, connection: socket.socket, line: bytes, deadline: float) -> None:
        try:
            if not self._write_lock.acquire(
                timeout=max(0, deadline - time.monotonic())
            ):
                raise TimeoutError("Thoth did not accept the request in time")
            try:
                write_before(connection, line, deadline)
            finally:
                self._write_lock.release()
        except OSError, ValueError:
            self._disconnect(connection)
            raise

    def _read(self, connection: socket.socket) -> None:
        try:
            with connection.makefile("rb") as stream:
                while line := stream.readline(MAX_REPLY + 1):
                    if len(line) > MAX_REPLY:
                        break
                    self._received(connection, json.loads(line))
        except OSError, ValueError, RecursionError:
            pass
        finally:
            self._lost(connection)

    def _received(self, connection: socket.socket, value: object) -> None:
        if not isinstance(value, dict) or value.get("jsonrpc") != "2.0":
            return
        if type(request_id := value.get("id")) is int:
            with self._lock:
                pending = self._pending.pop(request_id, None)
            if pending is not None:
                self._complete(pending, value)
        elif isinstance(method := value.get("method"), str):
            params = value.get("params")
            if isinstance(params, dict):
                self._deliver(lambda: self._notify_current(connection, method, params))

    def _notify_current(
        self, connection: socket.socket, method: str, params: Message
    ) -> None:
        with self._lock:
            current = self._socket is connection
        if current:
            self._notify(method, params)

    @staticmethod
    def _complete(pending: Future[object], value: Message) -> None:
        if isinstance(error := value.get("error"), dict):
            code, message = error.get("code"), error.get("message")
            if type(code) is int and isinstance(message, str):
                pending.set_exception(RemoteError(code, message))
                return
        if "result" in value:
            pending.set_result(value["result"])
            return
        pending.set_exception(ConnectionError("Invalid response from Thoth"))

    def _lost(self, connection: socket.socket) -> None:
        with self._lock:
            if self._socket is connection:
                self._socket = None
                self._ready = False
                self._closed.set()
                pending, self._pending = self._pending, {}
            else:
                pending = {}
        connection.close()
        for future in pending.values():
            future.set_exception(ConnectionError("Thoth is not reachable"))

    def close(self) -> None:
        with self._lock:
            connection = self._socket
        if connection is not None:
            self._disconnect(connection)

    def _disconnect(self, connection: socket.socket) -> None:
        with suppress(OSError):
            connection.shutdown(socket.SHUT_RDWR)
        self._lost(connection)

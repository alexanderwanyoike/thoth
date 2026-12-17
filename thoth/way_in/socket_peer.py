from collections.abc import Callable
from socket import socket

from gi.repository import GLib, GLibUnix

from thoth.background import off_main_loop
from thoth.glib_loop import on_main_loop
from thoth.way_in.rpc_message import Message, Request, RpcFailure, line_of, reply
from thoth.way_in.rpc_session import RpcSession

MAX_LINE = 4 * 1024 * 1024
MAX_OUTPUT = 32 * 1024 * 1024
MAX_PENDING_CALLS = 16
READ_CONDITIONS = GLib.IOCondition.IN | GLib.IOCondition.HUP | GLib.IOCondition.ERR


class SocketPeer:
    def __init__(
        self,
        connection: socket,
        session: RpcSession,
        closed: Callable[[SocketPeer], None],
        started: Callable[[], None],
        finished: Callable[[], None],
    ) -> None:
        self._connection = connection
        self.session = session
        self._closed = closed
        self._started = started
        self._finished = finished
        self._input = bytearray()
        self._output = bytearray()
        self._write_source = 0
        self._pending_calls = 0
        self._ended = False
        self._read_source = GLibUnix.fd_add_full(
            GLib.PRIORITY_DEFAULT, connection.fileno(), READ_CONDITIONS, self._read
        )

    def _read(self, _fd: int, condition: object) -> bool:
        try:
            chunk = self._connection.recv(65536)
        except BlockingIOError:
            return True
        except OSError:
            chunk = b""
        if not chunk:
            self._input_ended(condition)
            return False
        self._input.extend(chunk)
        while (end := self._input.find(b"\n")) >= 0:
            if end > MAX_LINE:
                self.close()
                return False
            line = bytes(self._input[:end])
            del self._input[: end + 1]
            self._request(line)
            if self._connection.fileno() == -1:
                return False
        if len(self._input) > MAX_LINE:
            self.close()
            return False
        return True

    def _input_ended(self, condition: object) -> None:
        self._read_source = 0
        if isinstance(condition, GLib.IOCondition) and (
            condition & GLib.IOCondition.HUP
        ):
            self.close()
            return
        # The peer only shut its writing side: answer first.
        self._ended = True
        self._close_when_answered()

    def _request(self, line: bytes) -> None:
        step = self.session.prepare(line)
        if step is None:
            return
        if not isinstance(step, Request):
            self.send(step)
            return
        if self._pending_calls >= MAX_PENDING_CALLS:
            self.send(reply(step.id, RpcFailure(-32000, "Too many pending calls")))
            return
        self._pending_calls += 1
        self._started()
        if step.method in self.session.in_order:
            self._completed(self.session.execute(step))
            return
        off_main_loop(
            lambda: self.session.execute(step),
            self._completed,
            lambda _: on_main_loop(
                lambda: self._completed(
                    reply(step.id, RpcFailure(-32603, "Internal error"))
                )
            ),
        )

    def _completed(self, message: Message) -> None:
        self._pending_calls -= 1
        self._finished()
        self.send(message)
        self._close_when_answered()

    def _close_when_answered(self) -> None:
        if self._ended and not self._pending_calls and not self._output:
            self.close()

    def send(self, message: Message) -> None:
        if self._connection.fileno() == -1:
            return
        try:
            line = line_of(self.session.outgoing(message))
        except ValueError, TypeError, RecursionError:
            self.close()
            return
        self._output.extend(line)
        if len(self._output) > MAX_OUTPUT:
            self.close()
        elif not self._write_source:
            self._write_source = GLibUnix.fd_add_full(
                GLib.PRIORITY_DEFAULT,
                self._connection.fileno(),
                GLib.IOCondition.OUT | GLib.IOCondition.HUP | GLib.IOCondition.ERR,
                self._write,
            )

    def _write(self, _fd: int, _condition: object) -> bool:
        try:
            sent = self._connection.send(self._output)
        except BlockingIOError:
            return True
        except OSError:
            self._write_source = 0
            self.close()
            return False
        del self._output[:sent]
        if self._output:
            return True
        self._write_source = 0
        self._close_when_answered()
        return False

    def close(self) -> None:
        if self._connection.fileno() == -1:
            return
        for source in (self._read_source, self._write_source):
            if source:
                GLib.source_remove(source)
        self._read_source = self._write_source = 0
        self._connection.close()
        self._closed(self)

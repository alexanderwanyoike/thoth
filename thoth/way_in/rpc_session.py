import sys
import traceback
from collections.abc import Callable
from time import monotonic

from thoth.way_in.remote_report import remote_notification, remote_result
from thoth.way_in.rpc_message import (
    VERSION,
    VERSION_MISMATCH,
    Message,
    Request,
    RpcFailure,
    reply,
    request_from,
)

type Dispatch = Callable[[str, Message], object]


class RpcSession:
    def __init__(
        self,
        dispatch: Dispatch,
        *,
        on_box: bool = True,
        in_order: frozenset[str] = frozenset(),
    ) -> None:
        self._dispatch = dispatch
        self._on_box = on_box
        self.in_order = in_order
        self.ready = False

    def receive(self, line: bytes) -> Message | None:
        step = self.prepare(line)
        if step is None:
            return None
        return self.outgoing(self.execute(step) if isinstance(step, Request) else step)

    def prepare(self, line: bytes) -> Request | Message | None:
        request = request_from(line)
        if request is None:
            return None
        if isinstance(request, RpcFailure):
            return reply(request.request_id, request)
        if request.method == "Hello":
            return reply(request.id, self._hello(request))
        if not self.ready:
            return reply(request.id, RpcFailure(-32002, "Hello required"))
        return request

    def _hello(self, request: Request) -> object:
        version = request.params.get("version")
        if type(version) is not int or version != VERSION:
            return RpcFailure(VERSION_MISMATCH, "Protocol version mismatch")
        self.ready = True
        return {"type": "hello", "version": VERSION, "on_box": self._on_box}

    def outgoing(self, message: Message) -> Message:
        return message if self._on_box else remote_notification(message, monotonic())

    def execute(self, request: Request) -> Message:
        if not self._on_box and request.method == "cards.answer_admin":
            return reply(request.id, RpcFailure(-32006, "Approve on the box"))
        try:
            result = self._dispatch(request.method, request.params)
            if not self._on_box and not isinstance(result, RpcFailure):
                result = remote_result(request.method, result, monotonic())
        except Exception:
            # The Screen gets no details; the service's stderr is the journal.
            print(f"Thoth: {request.method} failed", file=sys.stderr)
            traceback.print_exc()
            result = RpcFailure(-32603, "Internal error")
        return reply(request.id, result)

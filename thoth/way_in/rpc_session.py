from collections.abc import Callable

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
    def __init__(self, dispatch: Dispatch) -> None:
        self._dispatch = dispatch
        self.ready = False

    def receive(self, line: bytes) -> Message:
        step = self.prepare(line)
        return self.execute(step) if isinstance(step, Request) else step

    def prepare(self, line: bytes) -> Request | Message:
        request = request_from(line)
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
        return {"type": "hello", "version": VERSION, "on_box": True}

    def execute(self, request: Request) -> Message:
        try:
            result = self._dispatch(request.method, request.params)
        except Exception:
            result = RpcFailure(-32603, "Internal error")
        return reply(request.id, result)

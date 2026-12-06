from collections.abc import Callable

from thoth.way_in.rpc_message import (
    VERSION,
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
        request = request_from(line)
        if isinstance(request, RpcFailure):
            return reply(request.request_id, request)
        return reply(request.id, self._call(request))

    def _call(self, request: Request) -> object:
        if request.method == "Hello":
            version = request.params.get("version")
            if type(version) is not int or version != VERSION:
                return RpcFailure(-32001, "Protocol version mismatch")
            self.ready = True
            return {"type": "hello", "version": VERSION, "on_box": True}
        if not self.ready:
            return RpcFailure(-32002, "Hello required")
        try:
            return self._dispatch(request.method, request.params)
        except KeyError, TypeError, ValueError:
            return RpcFailure(-32602, "Invalid params")
        except Exception:
            return RpcFailure(-32603, "Internal error")

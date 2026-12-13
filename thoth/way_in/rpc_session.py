import sys
import traceback
from collections.abc import Callable
from time import monotonic

from thoth.engine import Attachment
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
from thoth.way_in.socket_policy import BOX, SocketPolicy
from thoth.way_in.wire_value import decode_arguments

type Dispatch = Callable[[str, Message], object]

#: Calls a peer on the remote socket may not make, with the reason it hears.
#: Why a remote peer may send no picture, keeping a file or naming one.
_ATTACH_ON_THE_BOX = "Attach on the box"
_BOX_ONLY = {
    "cards.answer_admin": "Approve on the box",
    "attachments.keep": _ATTACH_ON_THE_BOX,
    "embeds.fetched": "Show pictures on the box",
    "embeds.allowed": "Show pictures on the box",
    "embeds.allow": "Show pictures on the box",
}
#: The error a remote peer hears for a call only the box may make.
_BOX_ONLY_CALL = -32006
#: Calls that carry a question, which a remote peer may make only with no
#: pictures: the owner chose that pictures come from the box alone.
_ASKING = {"conversation.ask", "conversation.queue", "conversation.send_now"}


class RpcSession:
    def __init__(self, dispatch: Dispatch, *, policy: SocketPolicy = BOX) -> None:
        self._dispatch = dispatch
        self._on_box = policy.on_box
        self.in_order = policy.in_order
        self._on_newer_screen = policy.on_newer_screen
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
            if type(version) is int and version > VERSION:
                self._on_newer_screen()
            return RpcFailure(VERSION_MISMATCH, "Protocol version mismatch")
        self.ready = True
        return {"type": "hello", "version": VERSION, "on_box": self._on_box}

    def outgoing(self, message: Message) -> Message:
        return message if self._on_box else remote_notification(message, monotonic())

    def execute(self, request: Request) -> Message:
        if not self._on_box and (refused := _refused_remotely(request)):
            return reply(request.id, RpcFailure(_BOX_ONLY_CALL, refused))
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


def _refused_remotely(request: Request) -> str | None:
    """Why a remote peer may not make this call, or None if it may."""
    if request.method in _BOX_ONLY:
        return _BOX_ONLY[request.method]
    return _ATTACH_ON_THE_BOX if _attaches(request) else None


def _attaches(request: Request) -> bool:
    """Whether a question names a picture; arguments that cannot be read are
    left for the route to refuse."""
    if request.method not in _ASKING:
        return False
    try:
        values = decode_arguments(request.params)
    except ValueError, TypeError, KeyError, RecursionError:
        return False
    return any(
        isinstance(value, tuple) and any(isinstance(each, Attachment) for each in value)
        for value in values
    )

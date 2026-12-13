import json
from dataclasses import dataclass

VERSION = 11
VERSION_MISMATCH = -32001

type RpcId = int | str | None
type Message = dict[str, object]


@dataclass(frozen=True)
class RpcFailure:
    code: int
    message: str
    request_id: RpcId = None


@dataclass(frozen=True)
class Request:
    id: RpcId
    method: str
    params: Message


def _invalid_constant(word: str) -> None:
    raise ValueError(f"Invalid JSON constant: {word}")


def request_from(line: bytes) -> Request | RpcFailure | None:
    """The request in ``line``; None for a notification, which gets no reply."""
    try:
        value: object = json.loads(line, parse_constant=_invalid_constant)
    except ValueError, RecursionError:
        return RpcFailure(-32700, "Parse error")
    if not isinstance(value, dict) or value.get("jsonrpc") != "2.0":
        return RpcFailure(-32600, "Invalid Request")
    id_, method = value.get("id"), value.get("method")
    if "id" not in value and isinstance(method, str):
        return None
    if (
        "id" not in value
        or not isinstance(id_, (int, str, type(None)))
        or isinstance(id_, bool)
        or not isinstance(method, str)
    ):
        return RpcFailure(-32600, "Invalid Request")
    params = value.get("params", {})
    if not isinstance(params, dict):
        return RpcFailure(-32602, "Invalid params", id_)
    return Request(id_, method, params)


def reply(request_id: RpcId, result: object) -> Message:
    message: Message = {"jsonrpc": "2.0", "id": request_id}
    if isinstance(result, RpcFailure):
        message["error"] = {"code": result.code, "message": result.message}
    else:
        message["result"] = result
    return message


def notification(method: str, params: Message) -> Message:
    return {"jsonrpc": "2.0", "method": method, "params": params}


def line_of(message: Message) -> bytes:
    return (
        json.dumps(message, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        + "\n"
    ).encode()

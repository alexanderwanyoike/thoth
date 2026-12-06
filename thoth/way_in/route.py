from collections.abc import Callable
from dataclasses import dataclass

from thoth.way_in.rpc_message import Message, RpcFailure
from thoth.way_in.wire_types import fits
from thoth.way_in.wire_value import decode_arguments, encode_value


@dataclass(frozen=True)
class Route:
    work: Callable[..., object]
    types: tuple[object, ...] = ()
    encode: Callable[[object], object] = encode_value

    def invoke(self, params: Message) -> object:
        args = decode_arguments(params)
        if len(args) != len(self.types) or not all(
            fits(value, kind) for value, kind in zip(args, self.types, strict=True)
        ):
            return RpcFailure(-32602, "Invalid params")
        result = self.work(*args)
        return result if isinstance(result, RpcFailure) else self.encode(result)

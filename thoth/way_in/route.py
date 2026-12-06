from collections.abc import Callable
from dataclasses import dataclass

from osiris.platform import HttpError

from thoth.programs import LaunchFailed, NoSuchProgram, ProgramBusy
from thoth.way_in.rpc_message import Message, RpcFailure
from thoth.way_in.wire_types import fits
from thoth.way_in.wire_value import decode_arguments, encode_value


@dataclass(frozen=True)
class Route:
    work: Callable[..., object]
    types: tuple[object, ...] = ()
    encode: Callable[[object], object] = encode_value

    def invoke(self, params: Message) -> object:
        try:
            args = decode_arguments(params)
        except KeyError, TypeError, ValueError, RecursionError:
            return RpcFailure(-32602, "Invalid params")
        if len(args) != len(self.types) or not all(
            fits(value, kind) for value, kind in zip(args, self.types, strict=True)
        ):
            return RpcFailure(-32602, "Invalid params")
        try:
            result = self.work(*args)
        except (
            HttpError,
            OSError,
            LaunchFailed,
            NoSuchProgram,
            ProgramBusy,
            ValueError,
        ) as error:
            return RpcFailure(-32000, str(error))
        return result if isinstance(result, RpcFailure) else self.encode(result)

from collections.abc import Callable
from dataclasses import dataclass

from osiris.platform import HttpError

from thoth.loop_call import LoopCall, direct
from thoth.programs import LaunchFailed, NoSuchProgram, ProgramBusy
from thoth.way_in.remote_error import NO_SUCH_PROGRAM
from thoth.way_in.rpc_message import Message, RpcFailure
from thoth.way_in.wire_types import fits
from thoth.way_in.wire_value import decode_arguments, encode_value


@dataclass(frozen=True)
class Route:
    work: Callable[..., object]
    types: tuple[object, ...] = ()
    encode: Callable[[object], object] = encode_value
    on_main: LoopCall = direct
    owner: bool = False

    def invoke(self, params: Message) -> object:
        try:
            args = decode_arguments(params)
        except KeyError, TypeError, ValueError, RecursionError:
            return RpcFailure(-32602, "Invalid params")
        if len(args) != len(self.types) or not all(
            fits(value, kind) for value, kind in zip(args, self.types, strict=True)
        ):
            return RpcFailure(-32602, "Invalid params")
        if self.owner:
            return self.on_main(lambda: self._result(args))
        return self._result(args)

    def _result(self, args: list[object]) -> object:
        try:
            result = self.work(*args)
        except NoSuchProgram as error:
            return RpcFailure(NO_SUCH_PROGRAM, str(error))
        except (
            HttpError,
            OSError,
            LaunchFailed,
            ProgramBusy,
            ValueError,
        ) as error:
            return RpcFailure(-32000, str(error))
        return (
            result
            if isinstance(result, RpcFailure)
            else self.on_main(lambda: self.encode(result))
        )

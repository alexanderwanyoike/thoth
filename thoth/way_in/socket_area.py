from typing import cast

from thoth.programs import NoSuchProgram
from thoth.way_in.remote_error import NO_SUCH_PROGRAM, RemoteError
from thoth.way_in.rpc_client import CALL_TIMEOUT, RpcClient
from thoth.way_in.wire_value import arguments, decode_value


class SocketArea:
    def __init__(self, rpc: RpcClient) -> None:
        self._rpc = rpc
        self._last: dict[tuple[object, ...], object] = {}

    def _read_or[T](self, method: str, default: T, *args: object) -> T:
        key = (method, *args)
        try:
            result = self._call(method, *args, timeout=2)
        except OSError:
            return cast(T, self._last.get(key, default))
        self._last[key] = result
        return cast(T, result)

    def _call(
        self, method: str, *args: object, timeout: float = CALL_TIMEOUT
    ) -> object:
        return decode_value(self._raw(method, *args, timeout=timeout))

    def _raw(self, method: str, *args: object, timeout: float = CALL_TIMEOUT) -> object:
        try:
            return self._rpc.call(method, arguments(*args), timeout=timeout)
        except RemoteError as error:
            if error.code == NO_SUCH_PROGRAM:
                raise NoSuchProgram(str(error)) from error
            raise

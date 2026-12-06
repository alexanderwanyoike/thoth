from thoth.programs import NoSuchProgram
from thoth.way_in.remote_error import NO_SUCH_PROGRAM, RemoteError
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.wire_value import arguments, decode_value


class SocketArea:
    def __init__(self, rpc: RpcClient) -> None:
        self._rpc = rpc

    def _call(self, method: str, *args: object) -> object:
        try:
            return decode_value(self._rpc.call(method, arguments(*args)))
        except RemoteError as error:
            if error.code == NO_SUCH_PROGRAM:
                raise NoSuchProgram(str(error)) from error
            raise

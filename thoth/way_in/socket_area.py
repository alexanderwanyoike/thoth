from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.wire_value import arguments, decode_value


class SocketArea:
    def __init__(self, rpc: RpcClient) -> None:
        self._rpc = rpc

    def _call(self, method: str, *args: object) -> object:
        return decode_value(self._rpc.call(method, arguments(*args)))

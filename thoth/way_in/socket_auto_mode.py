import time

from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_area import SocketArea

_AUTO_MODE_TTL = 2.0


class SocketAutoMode(SocketArea):
    def __init__(self, rpc: RpcClient) -> None:
        super().__init__(rpc)
        self._cached: tuple[bool, float] | None = None

    def clear_cache(self) -> None:
        self._cached = None

    def enabled(self) -> bool:
        cached = self._cached
        if cached is not None and time.monotonic() - cached[1] < _AUTO_MODE_TTL:
            return cached[0]
        result, answered = self._answered_or("auto_mode.enabled", False)
        if answered:
            self._cached = (result, time.monotonic())
        return result

    def set(self, *, on: bool) -> None:
        self._call("auto_mode.set", on)
        self._cached = (on, time.monotonic())

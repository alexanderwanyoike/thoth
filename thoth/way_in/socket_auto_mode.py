from thoth.way_in.kept_reads import KeptReads
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_area import SocketArea

_AUTO_MODE_TTL = 2.0


class SocketAutoMode(SocketArea):
    def __init__(self, rpc: RpcClient) -> None:
        super().__init__(rpc)
        self._kept = KeptReads[str, bool](_AUTO_MODE_TTL)

    def clear_cache(self) -> None:
        self._kept.clear()

    def enabled(self) -> bool:
        return self._kept.read(
            "enabled", lambda: self._answered_or("auto_mode.enabled", False)
        )

    def set(self, *, on: bool) -> None:
        self._call("auto_mode.set", on)
        self._kept.keep("enabled", on)

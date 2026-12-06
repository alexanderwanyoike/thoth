
from thoth.way_in.socket_area import SocketArea


class SocketAutoMode(SocketArea):
    def enabled(self) -> bool:
        return self._read_or("auto_mode.enabled", False)

    def set(self, *, on: bool) -> None:
        self._call("auto_mode.set", on)

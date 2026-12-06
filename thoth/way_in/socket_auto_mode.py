from typing import cast

from thoth.way_in.socket_area import SocketArea


class SocketAutoMode(SocketArea):
    def enabled(self) -> bool:
        return cast(bool, self._call("auto_mode.enabled"))

    def set(self, *, on: bool) -> None:
        self._call("auto_mode.set", on)

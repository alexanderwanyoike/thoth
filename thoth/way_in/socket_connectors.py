from pathlib import Path
from typing import cast

from thoth.connectors import Connector, State
from thoth.picker import Entry
from thoth.way_in.socket_area import SocketArea


class SocketConnectors(SocketArea):
    def read(self) -> list[Connector]:
        return cast(list[Connector], self._call("connectors.read"))

    def save(self, connector: Connector) -> bool:
        return cast(bool, self._call("connectors.save", connector))

    def remove(self, name: str) -> bool:
        return cast(bool, self._call("connectors.remove", name))

    def states(self, directory: Path) -> dict[str, State]:
        return cast(dict[str, State], self._call("connectors.states", directory))

    def offered(self, directory: Path) -> list[Entry]:
        return cast(list[Entry], self._call("connectors.offered", directory))

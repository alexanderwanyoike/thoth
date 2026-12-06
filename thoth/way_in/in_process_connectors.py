from collections.abc import Callable
from pathlib import Path

from thoth.connectors import Connector, State
from thoth.picker import Entry
from thoth.tools import ConnectorJobs, Servers


class InProcessConnectors:
    def __init__(self, jobs: ConnectorJobs, servers: Callable[[], Servers]) -> None:
        self._jobs = jobs
        self._servers = servers

    def read(self) -> list[Connector]:
        return self._jobs.read()

    def save(self, connector: Connector) -> bool:
        return self._jobs.save(connector)

    def remove(self, name: str) -> bool:
        return self._jobs.remove(name)

    def states(self, directory: Path) -> dict[str, State]:
        return self._jobs.states(self._servers(), directory)

    def offered(self, directory: Path) -> list[Entry]:
        return self._jobs.offered(self._servers(), directory)

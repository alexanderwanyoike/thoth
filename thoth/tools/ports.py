"""What the tools module needs from the Engine."""

from pathlib import Path
from typing import Protocol

from thoth.connectors import State
from thoth.picker import Entry


class Skills(Protocol):
    def skills(self, directory: Path) -> list[Entry]:
        """The skills a session in the folder can load."""
        ...


class Servers(Protocol):
    def connector_states(self, directory: Path) -> dict[str, State]: ...

    def resources(self, directory: Path) -> list[Entry]: ...

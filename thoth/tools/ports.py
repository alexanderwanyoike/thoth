"""The tools module's ports: the Engine's, for Skills and MCP servers, and
the repositories its use cases read and write."""

from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from thoth.connectors import State
from thoth.picker import Entry
from thoth.proposals import Proposal
from thoth.skill_rules import SkillInfo


class Skills(Protocol):
    def skills(self, directory: Path) -> list[Entry]:
        """The skills a session in the folder can load."""
        ...


class Servers(Protocol):
    def connector_states(self, directory: Path) -> dict[str, State]: ...

    def resources(self, directory: Path) -> list[Entry]: ...


class SkillDetails(Protocol):
    def skill_details(self, directory: Path) -> list[SkillInfo]:
        """Each skill a session in the folder can load, and where it came from."""
        ...


class ConfigFile(Protocol):
    """The Engine's config, where skill rules and connectors are kept."""

    def read(self) -> dict[str, Any]:
        """The config; empty where there is none or it is not plain JSON."""
        ...

    def edit(self, change: Callable[[dict[str, Any]], bool]) -> bool:
        """Change it if it is plain JSON and ``change`` says so; whether it
        could be changed."""
        ...


class SkillShelf(Protocol):
    def keep(self, proposal: Proposal) -> None:
        """Write a proposed skill among the person's own."""
        ...


class SkillDecisions(Protocol):
    def decided(self) -> dict[str, bool]:
        """Each proposed skill the person kept or declined, by name."""
        ...

    def record(self, name: str, *, kept: bool) -> None: ...

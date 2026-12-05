"""The tools module's use cases."""

from pathlib import Path

from thoth.connectors import (
    Connector,
    State,
    connectors,
    offered_servers,
    removed,
    saved,
    theirs,
)
from thoth.picker import Entry
from thoth.proposals import Proposal
from thoth.skill_rules import SkillInfo, choice_of, chosen, origin_of
from thoth.tools.ports import (
    ConfigFile,
    Servers,
    SkillDecisions,
    SkillDetails,
    Skills,
    SkillShelf,
)


class SkillJobs:
    """Reading, choosing, keeping and declining skills, and the skills the
    picker offers."""

    def __init__(
        self,
        config: ConfigFile,
        shelf: SkillShelf,
        decisions: SkillDecisions,
        home: Path,
    ) -> None:
        self._config = config
        self._shelf = shelf
        self._decisions = decisions
        self._home = home

    def skills(self, engine: SkillDetails, directory: Path) -> list[SkillInfo]:
        """The skills a session in the folder can load, as the Engine connected
        now finds them."""
        return engine.skill_details(directory)

    def choice(self, skill: str) -> str:
        return choice_of(self._config.read(), skill)

    def choose(self, skill: str, choice: str) -> bool:
        """Whether the choice could be saved. A commented config is left to the
        person."""
        return self._config.edit(lambda config: bool(chosen(config, skill, choice)))

    def offered(self, engine: Skills, directory: Path) -> list[Entry]:
        """The skills the picker offers. A skill turned off is not offered."""
        return [e for e in engine.skills(directory) if self.choice(e.key) != "off"]

    def origin(self, path: str, directory: Path) -> str:
        return origin_of(path, self._home, directory)

    def keep(self, proposal: Proposal) -> None:
        self._shelf.keep(proposal)
        self._decisions.record(proposal.name, kept=True)

    def decline(self, proposal: Proposal) -> None:
        self._decisions.record(proposal.name, kept=False)

    def decided(self, name: str) -> bool | None:
        return self._decisions.decided().get(name)


class ConnectorJobs:
    """Reading, saving and removing the person's MCP servers, and the servers
    the picker offers."""

    def __init__(self, config: ConfigFile) -> None:
        self._config = config

    def read(self) -> list[Connector]:
        return connectors(self._config.read())

    def save(self, connector: Connector) -> bool:
        """Whether it could be saved. A commented config is left to the
        person."""
        return self._config.edit(lambda config: bool(saved(config, connector)))

    def remove(self, name: str) -> bool:
        return self._config.edit(lambda config: bool(removed(config, name)))

    def states(self, engine: Servers, directory: Path) -> dict[str, State]:
        """The person's servers as the Engine connected now finds them."""
        return theirs(engine.connector_states(directory))

    def offered(self, engine: Servers, directory: Path) -> list[Entry]:
        """The servers the picker offers, with their resources. It offers only
        the person's servers that work now."""
        return offered_servers(engine.connector_states(directory)) + engine.resources(
            directory
        )

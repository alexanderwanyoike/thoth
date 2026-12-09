"""What the Settings tabs read and change for where the Conversation on
screen runs: its Skills, its connectors' states and the rules the Engine
keeps."""

from pathlib import Path
from typing import Protocol

from thoth.connectors import State as ConnectorState
from thoth.saved_rules import SavedRule
from thoth.skill_rules import SkillInfo
from thoth.way_in import Client


class SettingsHost(Protocol):
    """What the Settings tabs read of the application, each time, as the
    Engine's ports change on each connect."""

    @property
    def directory(self) -> Path: ...

    client: Client


class SettingsData:
    def __init__(self, host: SettingsHost) -> None:
        self._host = host

    def read_saved_rules(self) -> list[SavedRule]:
        return self._host.client.rules.rules()

    def remove_saved_rule(self, rule: SavedRule) -> None:
        self._host.client.rules.remove(rule)

    def read_skills(self) -> list[SkillInfo]:
        """The skills a session where the Conversation runs can load."""
        host = self._host
        return host.client.skills.skills(host.directory)

    def skill_origin(self, path: str) -> str:
        return self._host.client.skills.origin(path, self._host.directory)

    def connector_states(self) -> dict[str, ConnectorState]:
        """As the Engine finds each server for the Conversation on screen."""
        host = self._host
        return host.client.connectors.states(host.directory)

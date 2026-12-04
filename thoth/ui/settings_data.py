"""What the Settings tabs read and change for where the Conversation on
screen runs: its skills, its connectors' states and the rules the Engine
keeps."""

from typing import Protocol

from thoth.connectors import State as ConnectorState
from thoth.harness import Harness
from thoth.permissions import PermissionJobs, SavedRules
from thoth.saved_rules import SavedRule
from thoth.skill_rules import SkillInfo
from thoth.tools import Servers, SkillDetails
from thoth.ui.tool_work import ConnectorWork, SkillWork


class SettingsHost(Protocol):
    """What the Settings tabs read of the application, each time, as the
    Engine's ports change on each connect."""

    harness: Harness
    skill_jobs: SkillWork
    connector_jobs: ConnectorWork
    permission_jobs: PermissionJobs
    skill_details: SkillDetails
    servers: Servers
    saved: SavedRules


class SettingsData:
    def __init__(self, host: SettingsHost) -> None:
        self._host = host

    def read_saved_rules(self) -> list[SavedRule]:
        return self._host.permission_jobs.saved_rules.rules(self._host.saved)

    def remove_saved_rule(self, rule: SavedRule) -> None:
        self._host.permission_jobs.saved_rules.remove(self._host.saved, rule)

    def read_skills(self) -> list[SkillInfo]:
        """The skills a session where the Conversation runs can load."""
        host = self._host
        return host.skill_jobs.skills(host.skill_details, host.harness.directory)

    def skill_origin(self, path: str) -> str:
        return self._host.skill_jobs.origin(path, self._host.harness.directory)

    def connector_states(self) -> dict[str, ConnectorState]:
        """As the Engine finds each server for the Conversation on screen."""
        host = self._host
        return host.connector_jobs.states(host.servers, host.harness.directory)

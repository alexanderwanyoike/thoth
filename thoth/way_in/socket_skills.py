from pathlib import Path
from typing import cast

from thoth.picker import Entry
from thoth.proposals import Proposal
from thoth.skill_rules import SkillInfo
from thoth.way_in.socket_area import SocketArea


class SocketSkills(SocketArea):
    def skills(self, directory: Path) -> list[SkillInfo]:
        return cast(list[SkillInfo], self._call("skills.skills", directory))

    def choice(self, skill: str) -> str:
        return cast(str, self._call("skills.choice", skill))

    def offered(self, directory: Path) -> list[Entry]:
        return cast(list[Entry], self._call("skills.offered", directory))

    def choose(self, skill: str, choice: str) -> bool:
        return cast(bool, self._call("skills.choose", skill, choice))

    def origin(self, path: str, directory: Path) -> str:
        return cast(str, self._call("skills.origin", path, directory))

    def keep(self, proposal: Proposal) -> None:
        self._call("skills.keep", proposal)

    def decline(self, proposal: Proposal) -> None:
        self._call("skills.decline", proposal)

    def decided(self, name: str) -> bool | None:
        return cast(bool | None, self._call("skills.decided", name))

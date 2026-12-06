from collections.abc import Callable
from pathlib import Path

from thoth.picker import Entry
from thoth.proposals import Proposal
from thoth.skill_rules import SkillInfo
from thoth.tools import SkillDetails, SkillJobs, Skills


class InProcessSkills:
    def __init__(
        self,
        jobs: SkillJobs,
        skills: Callable[[], Skills],
        details: Callable[[], SkillDetails],
    ) -> None:
        self._jobs = jobs
        self._skills = skills
        self._details = details

    def skills(self, directory: Path) -> list[SkillInfo]:
        return self._jobs.skills(self._details(), directory)

    def choice(self, skill: str) -> str:
        return self._jobs.choice(skill)

    def offered(self, directory: Path) -> list[Entry]:
        return self._jobs.offered(self._skills(), directory)

    def choose(self, skill: str, choice: str) -> bool:
        return self._jobs.choose(skill, choice)

    def origin(self, path: str, directory: Path) -> str:
        return self._jobs.origin(path, directory)

    def keep(self, proposal: Proposal) -> None:
        self._jobs.keep(proposal)

    def decline(self, proposal: Proposal) -> None:
        self._jobs.decline(proposal)

    def decided(self, name: str) -> bool | None:
        return self._jobs.decided(name)

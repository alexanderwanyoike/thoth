from dataclasses import dataclass
from pathlib import Path

from osiris.platform import FileSystem

from thoth.proposals import Proposal, skill_file, skill_path


@dataclass(frozen=True)
class FileSkillShelf:
    """The person's own skills, where the Engine finds them."""

    _files: FileSystem
    _home: Path

    def keep(self, proposal: Proposal) -> None:
        self._files.write(skill_path(self._home, proposal), skill_file(proposal))

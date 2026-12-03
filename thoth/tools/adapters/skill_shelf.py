from pathlib import Path

from osiris.platform import FileSystem

from thoth.proposals import Proposal, skill_file, skill_path


class FileSkillShelf:
    """The person's own skills, where the Engine finds them."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._home = home

    def keep(self, proposal: Proposal) -> None:
        self._files.write(skill_path(self._home, proposal), skill_file(proposal))

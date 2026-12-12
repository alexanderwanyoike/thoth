from collections.abc import Callable
from pathlib import Path

from thoth.conversations.domain import SavedProjects
from thoth.conversations.ports import ProjectRepository


class Projects:
    """The Projects the person creates and removes."""

    def __init__(self, repository: ProjectRepository, now: Callable[[], str]) -> None:
        self._repository = repository
        self._now = now

    def read(self) -> SavedProjects:
        return self._repository.read()

    def create(self, name: str, folder: Path) -> None:
        self._repository.keep(self.read().created(name, folder, self._now()))

    def remove(self, folder: Path) -> None:
        self._repository.keep(self.read().removed(folder))

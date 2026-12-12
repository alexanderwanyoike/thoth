import os
import threading
from collections.abc import Callable
from pathlib import Path

from thoth.conversations.domain import SavedProjects
from thoth.conversations.ports import ProjectRepository


class Projects:
    """The Projects the person creates and removes."""

    def __init__(self, repository: ProjectRepository, now: Callable[[], str]) -> None:
        self._repository = repository
        self._now = now
        # Each Screen's call runs on its own worker, a change is a read then
        # a write of the whole file, and a write empties it before it fills it.
        self._changing = threading.Lock()

    def read(self) -> SavedProjects:
        with self._changing:
            return self._repository.read()

    def create(self, name: str, folder: Path) -> None:
        with self._changing:
            self._repository.keep(
                self._repository.read().created(name, _plain(folder), self._now())
            )

    def remove(self, folder: Path) -> None:
        with self._changing:
            self._repository.keep(self._repository.read().removed(_plain(folder)))


def _plain(folder: Path) -> Path:
    """The folder written one way. Links are not followed, as no code here
    reads the folder."""
    if not folder.is_absolute():
        raise ValueError(f"A Project's folder must be absolute: {folder}")
    return Path(os.path.normpath(folder))

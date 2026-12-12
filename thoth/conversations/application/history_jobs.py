from collections.abc import Callable
from dataclasses import dataclass

from thoth.conversations.application.archive import Archive
from thoth.conversations.application.delete import Delete
from thoth.conversations.application.history_details import HistoryDetails
from thoth.conversations.application.load_history import LoadHistory
from thoth.conversations.application.open_past import OpenPast
from thoth.conversations.application.projects import Projects
from thoth.conversations.ports import MainLoopCall


def at_once[T](work: Callable[[], T]) -> T:
    return work()


@dataclass(frozen=True)
class HistoryJobs:
    """The history use cases, built together in the composition root."""

    load: LoadHistory
    open: OpenPast
    archive: Archive
    delete: Delete
    details: HistoryDetails
    projects: Projects
    on_main: MainLoopCall = at_once

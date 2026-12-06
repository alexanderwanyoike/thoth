from dataclasses import dataclass

from thoth.conversations.application.archive import Archive
from thoth.conversations.application.delete import Delete
from thoth.conversations.application.history_details import HistoryDetails
from thoth.conversations.application.load_history import LoadHistory
from thoth.conversations.application.open_past import OpenPast


@dataclass(frozen=True)
class HistoryJobs:
    """The history use cases, built together in the composition root."""

    load: LoadHistory
    open: OpenPast
    archive: Archive
    delete: Delete
    details: HistoryDetails

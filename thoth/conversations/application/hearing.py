"""Hears the Engine."""

from thoth.conversations.ports import Handles, Reports
from thoth.engine import Event


class Hearing:
    """Passes each Engine event through the Harness and reports what the
    Harness makes of it, to each job that reacts to a change."""

    def __init__(self, harness: Handles, reports: Reports) -> None:
        self._harness = harness
        self._reports = reports

    def heard(self, event: Event, *, restored: bool = False) -> None:
        change = (
            self._harness.restore_waiting(event)
            if restored
            else self._harness.handle(event)
        )
        if change is not None:
            self._reports.report(change)

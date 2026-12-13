"""Hears the Engine."""

from dataclasses import replace

from thoth.conversations.ports import Handles, Reports, ShownPictures
from thoth.engine import Event, ToolFinished


class Hearing:
    """Passes each Engine event through the Harness and reports what the
    Harness makes of it, to each job that reacts to a change."""

    def __init__(
        self, harness: Handles, reports: Reports, shown: ShownPictures
    ) -> None:
        self._harness = harness
        self._reports = reports
        self._shown = shown

    def heard(self, event: Event, *, restored: bool = False) -> None:
        change = (
            self._harness.restore_waiting(event)
            if restored
            else self._harness.handle(event)
        )
        if isinstance(change, ToolFinished) and change.pictures:
            change = self._kept(change)
        if change is not None:
            self._reports.report(change)

    def _kept(self, finished: ToolFinished) -> ToolFinished:
        """``finished`` with its pictures kept as files."""
        kept = (
            self._shown.keep_shown(finished.session, finished.call, place, picture)
            for place, picture in enumerate(finished.pictures)
        )
        return replace(
            finished,
            pictures=(),
            shown=tuple(file for file in kept if file is not None),
        )

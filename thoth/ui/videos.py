"""The window's videos: one has a player, and one is read for its still, at a
time."""

from collections.abc import Callable
from typing import Protocol, cast

from thoth.ui.still_reader import StillReader


class Played(Protocol):
    def rest(self) -> None: ...

    def pause(self) -> None: ...

    def weak_ref(self) -> Callable[[], object]: ...


class Videos:
    def __init__(self, stills: StillReader | None = None) -> None:
        self.stills = stills or StillReader()
        # Not held: a closed Conversation's video must go with its turn. This
        # is GObject's weak_ref, as Python's loses a widget only GTK holds.
        self._playing: Callable[[], object] = lambda: None

    def plays(self, video: Played) -> None:
        """``video`` is about to open its player; the one before closes."""
        before = self._current()
        if before is not None and before is not video:
            before.rest()
        self._playing = video.weak_ref()

    def pause(self) -> None:
        playing = self._current()
        if playing is not None:
            playing.pause()

    def _current(self) -> Played | None:
        return cast(Played | None, self._playing())

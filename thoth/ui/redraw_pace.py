"""When an answer that streams is drawn again."""

import time
from collections.abc import Callable
from dataclasses import dataclass

from gi.repository import GLib

#: The least time between two draws, in seconds: words still seem to flow.
_LEAST = 0.05
#: The most, however slow a draw is: the answer still seems to be written.
_MOST = 1.0
#: How many times as long as a draw took the window is then left free. A draw
#: reads the whole answer again, so a long one takes a share of the window
#: that stays the same, not one that grows until nothing else gets in.
_FREE = 4


def _once_settled(work: Callable[[], bool]) -> None:
    """Do the work once what was drawn is laid out: below GTK's own work, or
    after a while, as a window whose every frame is slow is never idle."""
    waiting: list[int] = []

    def done(other: int) -> bool:
        GLib.source_remove(waiting[other])
        return work()

    waiting.append(GLib.idle_add(done, 1, priority=GLib.PRIORITY_LOW))
    waiting.append(GLib.timeout_add(round(_MOST * 1000), done, 0))


@dataclass(frozen=True)
class RedrawTimes:
    #: Does the work once, after that many milliseconds.
    later: Callable[[int, Callable[[], bool]], object] = GLib.timeout_add
    #: Does the work once the window has nothing left to do.
    settled: Callable[[Callable[[], bool]], object] = _once_settled
    clock: Callable[[], float] = time.monotonic


class RedrawPace:
    def __init__(self, draw: Callable[[], None], times: RedrawTimes) -> None:
        self._draw = draw
        self._times = times
        self._wanted = False
        #: From when a draw is put off until GTK has laid it out.
        self._under_way = False
        self._started = 0.0
        self._took = 0.0

    def soon(self) -> None:
        """Draw what has come by then, once."""
        self._wanted = True
        if not self._under_way:
            self._put_off()

    def _put_off(self) -> None:
        self._under_way = True
        wait = min(max(_LEAST, self._took * _FREE), _MOST)
        self._times.later(round(wait * 1000), self._now)

    def _now(self) -> bool:
        self._wanted = False
        self._started = self._times.clock()
        # Asked for first, so a draw that fails does not stop the next.
        self._times.settled(self._done)
        self._draw()
        return False

    def _done(self) -> bool:
        self._took = self._times.clock() - self._started
        self._under_way = False
        if self._wanted:
            self._put_off()
        return False

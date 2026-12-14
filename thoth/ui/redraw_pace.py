"""When an answer that streams is drawn again."""

from collections.abc import Callable

#: The least time between two draws, in seconds: words still seem to flow.
_LEAST = 0.05
#: How many times as long as a draw took the window is then left free. A draw
#: reads the whole answer again, so a long one takes a share of the window
#: that stays the same, not one that grows until nothing else gets in.
_FREE = 4

#: Does the work once, after that many milliseconds.
type Later = Callable[[int, Callable[[], bool]], object]


class RedrawPace:
    def __init__(
        self, draw: Callable[[], None], later: Later, clock: Callable[[], float]
    ) -> None:
        self._draw = draw
        self._later = later
        self._clock = clock
        self._due = False
        self._took = 0.0

    def soon(self) -> None:
        """Draw what has come by then, once."""
        if self._due:
            return
        self._due = True
        wait = max(_LEAST, self._took * _FREE)
        self._later(round(wait * 1000), self._now)

    def _now(self) -> bool:
        self._due = False
        started = self._clock()
        self._draw()
        self._took = self._clock() - started
        return False

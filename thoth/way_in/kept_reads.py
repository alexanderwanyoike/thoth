import time
from collections.abc import Callable, Hashable


class KeptReads[K: Hashable, V]:
    """Replies from the service kept for ``seconds``, so a switch does not
    wait on the socket for a read it made a moment ago."""

    def __init__(self, seconds: float) -> None:
        self._seconds = seconds
        self._kept: dict[K, tuple[V, float]] = {}

    def read(self, key: K, fetch: Callable[[], tuple[V, bool]]) -> V:
        """The kept reply while it is fresh, else what ``fetch`` gives. That
        is kept only when the service answered it, never a fallback."""
        kept = self._kept.get(key)
        if kept is not None and time.monotonic() - kept[1] < self._seconds:
            return kept[0]
        value, answered = fetch()
        if answered:
            self.keep(key, value)
        return value

    def keep(self, key: K, value: V) -> None:
        self._kept[key] = (value, time.monotonic())

    def forget(self, key: K) -> None:
        self._kept.pop(key, None)

    def clear(self) -> None:
        self._kept.clear()

from collections import deque
from collections.abc import Callable

from thoth.background import Background


class OrderedActions:
    def __init__(
        self,
        background: Background,
        refresh: Callable[[], object],
        failed: Callable[[Exception], None],
    ) -> None:
        self._background = background
        self._refresh = refresh
        self._failed = failed
        self._pending: deque[tuple[Callable[[], object], Callable[[], object]]] = (
            deque()
        )
        self._active = False

    def submit(
        self,
        action: Callable[[], object],
        succeeded: Callable[[], object] = lambda: None,
    ) -> None:
        """Run ``action`` after those before it; ``succeeded`` runs on the
        main loop once it has, before the refresh."""
        self._pending.append((action, succeeded))
        if not self._active:
            self._next()

    def _next(self) -> None:
        if not self._pending:
            self._active = False
            return
        self._active = True
        action, succeeded = self._pending.popleft()

        def work() -> Exception | None:
            try:
                action()
            except Exception as error:
                return error
            return None

        def done(error: Exception | None) -> None:
            try:
                if error is not None:
                    self._failed(error)
                else:
                    succeeded()
                    self._refresh()
            finally:
                self._next()

        self._background(work, done)

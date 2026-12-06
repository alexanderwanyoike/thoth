from collections import deque
from collections.abc import Callable

from thoth.engine import ModelRef
from thoth.ui.background import Background
from thoth.way_in import AccountsClient


class ModelChoices:
    """Send a Screen's model choices in click order."""

    def __init__(
        self,
        client: AccountsClient,
        background: Background,
        refresh: Callable[[], object],
        failed: Callable[[Exception], None],
    ) -> None:
        self._client = client
        self._background = background
        self._refresh = refresh
        self._failed = failed
        self._pending: deque[tuple[str | None, ModelRef]] = deque()
        self._active = False

    def choose(self, session: str | None, model: ModelRef) -> None:
        self._pending.append((session, model))
        if not self._active:
            self._next()

    def _next(self) -> None:
        if not self._pending:
            self._active = False
            return
        self._active = True
        session, model = self._pending.popleft()

        def work() -> Exception | None:
            try:
                self._client.choose_model(session, model)
            except Exception as error:
                return error
            return None

        def done(error: Exception | None) -> None:
            try:
                if error is not None:
                    self._failed(error)
                else:
                    self._refresh()
            finally:
                self._next()

        self._background(work, done)

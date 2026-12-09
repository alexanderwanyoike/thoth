from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from thoth.engine import Event
from thoth.way_in.in_process_engine import InProcessEngine

if TYPE_CHECKING:
    from thoth.bootstrap.engine_link import Connection


class EngineServiceEvents:
    def __init__(
        self,
        engine: InProcessEngine,
        heard: Callable[[Event], None],
        dispatch: Callable[[Callable[[], None]], None] = lambda work: work(),
        before: Callable[[Event], None] = lambda _: None,
    ) -> None:
        self._engine = engine
        self._heard = heard
        self._dispatch = dispatch
        self._before = before

    def engine_connected(self, connected: Connection) -> None:
        self._dispatch(lambda: self._engine.connected(connected.pid))

    def engine_event(self, event: Event) -> None:
        self._before(event)
        self._heard(event)

    def engine_unreachable(self, message: str) -> None:
        self._dispatch(lambda: self._engine.unreachable(message))

"""One Engine's place behind the router, as its connection sees it."""

from collections.abc import Callable
from typing import Protocol

from thoth.engine import Engine, EngineCalls
from thoth.engine.application.engine_router import EngineRouter


class RoutedReconnects(Protocol):
    """The Harness, as each connect gives it the router."""

    def reconnect(
        self,
        engine: EngineCalls,
        *,
        restarted: bool,
        ours: Callable[[str], bool],
    ) -> None: ...


class EngineSlot:
    """Each connect of the Engine ``name`` puts it in the router, and tells
    the Harness which Conversations were on it."""

    def __init__(
        self, name: str, router: EngineRouter, harness: RoutedReconnects
    ) -> None:
        self._name = name
        self._router = router
        self._harness = harness

    def reconnect(self, engine: Engine, *, restarted: bool) -> None:
        self._router.use(self._name, engine)
        self._harness.reconnect(
            self._router,
            restarted=restarted,
            ours=lambda session: self._router.engine_of(session) == self._name,
        )

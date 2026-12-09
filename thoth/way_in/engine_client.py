from collections.abc import Callable
from typing import Protocol

from thoth.way_in.engine_state import EngineState


class EngineClient(Protocol):
    def start(self) -> None: ...

    def state(self) -> EngineState: ...
    def subscribe(self, *subscribers: Callable[[EngineState], None]) -> None: ...

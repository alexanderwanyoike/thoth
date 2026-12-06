from collections.abc import Callable
from typing import cast

from thoth.way_in.engine_state import EngineState
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_area import SocketArea


class SocketEngine(SocketArea):
    def __init__(
        self, rpc: RpcClient, deliver: Callable[[Callable[[], None]], None]
    ) -> None:
        super().__init__(rpc)
        self._deliver = deliver
        self._state = EngineState(False, "Starting the Engine...", None, starting=True)
        self._subscribers: list[Callable[[EngineState], None]] = []

    def start(self) -> None:
        self._rpc.start()
        state = cast(EngineState, self._call("engine.state"))
        self._deliver(lambda: self.changed(state))

    def state(self) -> EngineState:
        return self._state

    def subscribe(self, *subscribers: Callable[[EngineState], None]) -> None:
        self._subscribers.extend(subscribers)

    def changed(self, state: EngineState) -> None:
        self._state = state
        for subscriber in self._subscribers:
            subscriber(state)

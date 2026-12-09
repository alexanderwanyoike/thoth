"""Draw the Engine state reported by the client."""

from typing import Protocol

from thoth.way_in import EngineState


class EventsHost(Protocol):
    def clear_problem(self) -> None: ...

    def refresh(self) -> bool: ...

    def refresh_offers(self) -> None: ...

    def start_waiting(self) -> bool: ...

    def load_history(self) -> None: ...


class EngineEvents:
    def __init__(self, host: EventsHost) -> None:
        self._host = host

    def changed(self, state: EngineState) -> None:
        host = self._host
        host.clear_problem()
        host.refresh()
        if state.service_reached:
            host.start_waiting()
        if state.connected:
            host.refresh_offers()
            host.load_history()

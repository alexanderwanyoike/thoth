import time
from collections.abc import Callable, Sequence
from typing import cast

from thoth.programs import ChangesRead, PreparedProgram, ProgramChange, ProgramState
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.socket_area import SocketArea

#: The service builds a Program before it answers a try or an install.
BUILD_TIMEOUT = 15 * 60.0

_STATE_TTL = 2.0


class SocketPrograms(SocketArea):
    def __init__(self, rpc: RpcClient) -> None:
        super().__init__(rpc)
        self._subscribers: list[Callable[[ProgramChange], None]] = []
        self._states: dict[str, tuple[ProgramState, float]] = {}

    def clear_cache(self) -> None:
        self._states.clear()

    def state(self, name: str) -> ProgramState:
        cached = self._states.get(name)
        if cached is not None and time.monotonic() - cached[1] < _STATE_TTL:
            return cached[0]
        result, answered = self._answered_or("programs.state", ProgramState(), name)
        if answered:
            self._states[name] = (result, time.monotonic())
        return result

    def any_busy(self) -> bool:
        return self._read_or("programs.any_busy", False)

    def try_program(self, name: str) -> PreparedProgram | None:
        self._states.pop(name, None)
        return cast(
            PreparedProgram | None,
            self._call("programs.try_program", name, timeout=BUILD_TIMEOUT),
        )

    def launched(self, name: str, launch_id: str, problem: str | None) -> bool:
        self._states.pop(name, None)
        return cast(bool, self._call("programs.launched", name, launch_id, problem))

    def install(self, name: str) -> None:
        self._states.pop(name, None)
        self._call("programs.install", name, timeout=BUILD_TIMEOUT)

    def fix(self, name: str, label: str) -> str | None:
        self._states.pop(name, None)
        return cast(str | None, self._call("programs.fix", name, label))

    def read(self, commits: Sequence[tuple[str, str]]) -> ChangesRead:
        return cast(ChangesRead, self._call("programs.read", tuple(commits)))

    def subscribe(self, *subscribers: Callable[[ProgramChange], None]) -> None:
        self._subscribers.extend(subscribers)

    def changed(self, change: ProgramChange) -> None:
        self._states[change.name] = (change.state, time.monotonic())
        for subscriber in self._subscribers:
            subscriber(change)

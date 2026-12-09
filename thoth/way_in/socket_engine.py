import traceback
from collections.abc import Callable
from threading import Event
from typing import cast

from thoth.way_in.engine_state import EngineState
from thoth.way_in.remote_error import RemoteError
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.rpc_message import VERSION_MISMATCH
from thoth.way_in.socket_area import SocketArea

RETRY_SECONDS = 1


class SocketEngine(SocketArea):
    def __init__(
        self,
        rpc: RpcClient,
        deliver: Callable[[Callable[[], None]], None],
        *,
        reconnect: bool = False,
        on_ready: Callable[[], None] = lambda: None,
        before_connect: Callable[[], None] = lambda: None,
    ) -> None:
        super().__init__(rpc)
        self._deliver = deliver
        self._reconnect = reconnect
        self._on_ready = on_ready
        self._before_connect = before_connect
        self._stop = Event()
        #: The last error written, so one that keeps coming back is written once.
        self._last_error = ""
        self._reported_change = Event()
        self._state = EngineState(
            False, "Connecting to Thoth", None, starting=True, service_reached=False
        )
        self._subscribers: list[Callable[[EngineState], None]] = []

    def start(self) -> None:
        if not self._reconnect:
            self._connect()
            return
        while not self._stop.is_set():
            problem = self._until_lost()
            if not self._stop.is_set():
                self._report(EngineState(False, problem, None, service_reached=False))
                self._stop.wait(RETRY_SECONDS)

    def _until_lost(self) -> str:
        try:
            self._connect()
            while not self._stop.is_set() and not self._rpc.wait_lost(0.25):
                if self._reported_change.is_set():
                    self._reported_change.clear()
                    self._sync()
        except RemoteError as error:
            if error.code == VERSION_MISMATCH:
                return "Osiris is restarting"
        except OSError:
            pass
        except Exception as error:
            # Whatever went wrong, the next attempt starts on a new connection.
            said = repr(error)
            if said != self._last_error:
                self._last_error = said
                traceback.print_exc()
        finally:
            self._rpc.close()
        return "Thoth is not reachable"

    def _connect(self) -> None:
        self._before_connect()
        self._rpc.start()
        self._sync()

    def _sync(self) -> None:
        state = cast(EngineState, self._call("engine.state", timeout=2))
        if self._reconnect:
            self._on_ready()
            self._last_error = ""
        self._report(state)

    def received(self, state: EngineState) -> None:
        if self._reconnect:
            self._reported_change.set()
        else:
            self.changed(state)

    def _report(self, state: EngineState) -> None:
        self._deliver(lambda: self.changed(state))

    def state(self) -> EngineState:
        return self._state

    def subscribe(self, *subscribers: Callable[[EngineState], None]) -> None:
        self._subscribers.extend(subscribers)

    def changed(self, state: EngineState) -> None:
        self._state = state
        for subscriber in self._subscribers:
            subscriber(state)

    def close(self) -> None:
        self._stop.set()
        self._rpc.close()

from types import SimpleNamespace

from thoth.way_in.engine_state import EngineState
from thoth.way_in.in_process_engine import InProcessEngine


def test_engine_client_starts_with_the_starting_state_and_subscribes() -> None:
    subscribers = []
    reports = SimpleNamespace(subscribe=lambda *jobs: subscribers.extend(jobs))
    client = InProcessEngine(reports, lambda _: None)
    received = []
    client.subscribe(received.append)
    assert subscribers == [received.append]
    assert client.state() == EngineState(False, "Starting the Engine...", None)


def test_connection_and_failure_update_the_engine_client_state() -> None:
    changes = []
    client = InProcessEngine(SimpleNamespace(), changes.append)
    client.connected(42)
    assert client.state() == EngineState(True, "", 42)
    client.unreachable("Cannot reach Engine")
    assert client.state() == EngineState(False, "Cannot reach Engine", None)
    assert changes == [
        EngineState(True, "", 42),
        EngineState(False, "Cannot reach Engine", None),
    ]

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

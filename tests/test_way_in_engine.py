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
    assert client.state() == EngineState(
        False, "Starting the Engine...", None, starting=True
    )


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


def test_the_engine_listener_reports_state_and_forwards_events_without_a_screen() -> (
    None
):
    from thoth.bootstrap.service_events import EngineServiceEvents
    from thoth.engine import Text

    changes, heard = [], []
    client = InProcessEngine(SimpleNamespace(), changes.append)
    listener = EngineServiceEvents(client, heard.append)
    listener.engine_connected(SimpleNamespace(pid=9))
    listener.engine_event(Text("ses_1", "answer"))
    listener.engine_unreachable("lost")
    assert heard == [Text("ses_1", "answer")]
    assert changes == [EngineState(True, "", 9), EngineState(False, "lost", None)]


def test_background_service_failure_reports_the_preconnect_problem() -> None:
    changes = []
    client = InProcessEngine(SimpleNamespace(), changes.append)
    client.work_failed(OSError("disk full"))
    assert client.state().problem == "disk full"
    assert changes == [EngineState(False, "disk full", None)]
    client.connected(1)
    client.work_failed(OSError("another problem"))
    assert client.state() == EngineState(True, "", 1)


def test_work_failure_does_not_replace_engine_disconnection_reason() -> None:
    client = InProcessEngine(SimpleNamespace(), lambda _: None)
    client.connected(1)
    client.unreachable("Connection lost")
    client.work_failed(OSError("disk full"))
    assert client.state().problem == "Connection lost"

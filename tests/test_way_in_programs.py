from pathlib import Path
from types import SimpleNamespace

from thoth.programs import ChangesRead, PreparedProgram, ProgramChange, ProgramState
from thoth.way_in.in_process_programs import InProcessPrograms


def test_client_try_program() -> None:
    calls = []
    expected = PreparedProgram(("./timer",), Path("/tmp/timer"))

    def call(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(prepare_try=call)
    changes = SimpleNamespace()
    client = InProcessPrograms(jobs, changes, SimpleNamespace())
    assert client.try_program("timer") == expected
    assert calls == [("timer",)]


def test_client_state() -> None:
    calls = []
    expected = ProgramState()

    def call(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(state=call)
    changes = SimpleNamespace()
    client = InProcessPrograms(jobs, changes, SimpleNamespace())
    assert client.state("timer") == expected
    assert calls == [("timer",)]


def test_client_any_busy() -> None:
    calls = []
    expected = True

    def call(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(any_busy=call)
    changes = SimpleNamespace()
    client = InProcessPrograms(jobs, changes, SimpleNamespace())
    assert client.any_busy() == expected
    assert calls == [()]


def test_client_launched() -> None:
    calls = []
    expected = None

    def call(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(launched=call)
    changes = SimpleNamespace()
    client = InProcessPrograms(jobs, changes, SimpleNamespace())
    assert client.launched("timer", None) is None
    assert calls == [
        (
            "timer",
            None,
        )
    ]


def test_client_install() -> None:
    calls = []
    expected = None

    def call(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(install=call)
    changes = SimpleNamespace()
    client = InProcessPrograms(jobs, changes, SimpleNamespace())
    assert client.install("timer") is None
    assert calls == [("timer",)]


def test_client_fix() -> None:
    calls = []
    expected = "fix it"

    def call(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(fix=call)
    changes = SimpleNamespace()
    client = InProcessPrograms(jobs, changes, SimpleNamespace())
    assert client.fix("timer", "Timer") == expected
    assert calls == [
        (
            "timer",
            "Timer",
        )
    ]


def test_client_read() -> None:
    calls = []
    expected = ChangesRead((), (), False)

    def call(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace()
    changes = SimpleNamespace(read=call)
    client = InProcessPrograms(jobs, changes, SimpleNamespace())
    assert client.read([("timer", "abc")]) == expected
    assert calls == [([("timer", "abc")],)]


def test_program_changes_reach_the_client_subscriber() -> None:
    subscribers = []
    reports = SimpleNamespace(subscribe=lambda *jobs: subscribers.extend(jobs))
    received = []
    client = InProcessPrograms(SimpleNamespace(), SimpleNamespace(), reports)
    client.subscribe(received.append)
    event = ProgramChange("timer", ProgramState(busy="Building…"))
    for subscriber in subscribers:
        subscriber(event)
    assert received == [event]

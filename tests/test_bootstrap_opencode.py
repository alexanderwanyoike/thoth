"""The composition root connects to opencode: it starts the service, reads
where it listens, and builds the opencode adapters for that connection."""

import json
from pathlib import Path

from osiris.platform import FakeFileSystem, FakeHttpClient, FakeIdentity, FakeRunner

from thoth.bootstrap.connection import EngineConnection
from thoth.bootstrap.opencode import opencode_connector
from thoth.engine_config import ENGINE_CONFIG
from thoth.opencode import SERVICE_FILE

from .test_engine_connection import Listener

URL = "http://127.0.0.1:4096"


def test_each_connect_starts_the_service_and_reaches_it_where_it_listens() -> None:
    home = Path("/home/tester")
    files = FakeFileSystem()
    files.write(
        home / SERVICE_FILE,
        json.dumps({"url": URL, "password": "secret", "pid": 4242}),
    )
    runner = FakeRunner()
    http = FakeHttpClient(
        replies={("POST", f"{URL}/api/session"): {"data": {"id": "ses_1"}}}
    )

    connected = opencode_connector(files, FakeIdentity(home=home), runner, http)()

    assert runner.commands == ["opencode service start"]
    assert connected.pid == 4242
    assert connected.engine.start() == "ses_1"
    assert http.requests[0][:2] == ("POST", f"{URL}/api/session")


def test_each_connect_writes_the_engines_starting_config_first() -> None:
    """The Engine reloads its config when it changes, so this holds for a
    service that was already running too."""
    home = Path("/home/tester")
    files = FakeFileSystem()
    files.write(
        home / SERVICE_FILE,
        json.dumps({"url": URL, "password": "secret", "pid": 4242}),
    )

    opencode_connector(files, FakeIdentity(home=home), FakeRunner(), FakeHttpClient())()

    assert "permissions" in json.loads(files.read(home / ENGINE_CONFIG))


def test_a_config_that_cannot_be_written_is_shown_as_the_engine_problem() -> None:
    home = Path("/home/tester")
    files = FakeFileSystem()
    files.write(home / ENGINE_CONFIG, json.dumps({"experimental": None}))
    runner = FakeRunner()
    connection = EngineConnection(
        opencode_connector(files, FakeIdentity(home=home), runner, FakeHttpClient()),
        wait=lambda: None,
    )

    connection.run_once(listener := Listener())

    assert listener.seen[0][0] == "problem"
    assert str(listener.seen[0][1]).startswith("The Engine is not reachable: ")
    assert runner.commands == []


def test_a_connect_says_whether_the_service_is_a_new_one() -> None:
    """A restarted service keeps its address and password but runs in a new
    process; a cut event stream finds the same process again."""
    home = Path("/home/tester")
    files = FakeFileSystem()

    def listening(pid: int) -> None:
        files.write(
            home / SERVICE_FILE,
            json.dumps({"url": URL, "password": "secret", "pid": pid}),
        )

    connect = opencode_connector(
        files, FakeIdentity(home=home), FakeRunner(), FakeHttpClient()
    )
    listening(41)
    connect()
    again = connect()
    listening(42)
    restarted = connect()

    assert again.restarted is False
    assert restarted.restarted is True


def test_a_service_with_no_process_id_is_taken_as_the_same_one() -> None:
    """With no process id a restart cannot be told from a cut stream. Taking
    each one as a restart would drop the answers of a service that runs on
    (ADR 0004, Not chosen)."""
    home = Path("/home/tester")
    files = FakeFileSystem()
    files.write(
        home / SERVICE_FILE,
        json.dumps({"url": URL, "password": "secret", "pid": None}),
    )
    connect = opencode_connector(
        files, FakeIdentity(home=home), FakeRunner(), FakeHttpClient()
    )

    connect()

    assert connect().restarted is False

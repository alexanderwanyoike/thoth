"""The composition root connects to opencode: it starts the service, reads
where it listens, and builds the opencode adapters for that connection."""

import json
from pathlib import Path

from osiris.platform import FakeFileSystem, FakeHttpClient, FakeIdentity, FakeRunner

from thoth.bootstrap.opencode import opencode_connector
from thoth.opencode import SERVICE_FILE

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

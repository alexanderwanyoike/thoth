from pathlib import Path
from types import SimpleNamespace

import pytest

from thoth.connectors import Connector
from thoth.way_in.in_process_connectors import InProcessConnectors


@pytest.mark.parametrize(
    ("method", "args", "delegated", "expected"),
    [
        ("read", (), (), []),
        (
            "save",
            (Connector("wiki", url="https://example.test/mcp"),),
            (Connector("wiki", url="https://example.test/mcp"),),
            True,
        ),
        ("remove", ("wiki",), ("wiki",), True),
        ("states", (Path("/home/tester"),), ("servers", Path("/home/tester")), {}),
        ("offered", (Path("/home/tester"),), ("servers", Path("/home/tester")), []),
    ],
)
def test_connectors_client_routes_each_call(method, args, delegated, expected) -> None:
    calls = []

    def action(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(**{method: action})
    client = InProcessConnectors(jobs, lambda: "servers")
    assert getattr(client, method)(*args) == expected
    assert calls == [delegated]


def test_connector_client_keeps_config_and_uses_the_current_engine() -> None:
    from osiris.platform import FakeFileSystem

    from thoth.bootstrap.engine_access import EngineAccess
    from thoth.bootstrap.not_connected import NotConnected
    from thoth.connectors import State
    from thoth.picker import Entry
    from thoth.tools import ConnectorJobs
    from thoth.tools.adapters.config_file import EngineConfigFile

    home = Path("/home/tester")
    access = EngineAccess(NotConnected())
    files = FakeFileSystem()
    client = InProcessConnectors(
        ConnectorJobs(EngineConfigFile(files, home)), lambda: access.current.engine
    )
    wiki = Connector("wiki", url="https://example.test/mcp")
    assert client.save(wiki)
    assert client.read() == [wiki]

    first = SimpleNamespace(
        connector_states=lambda _: {"wiki": State("connected")}, resources=lambda _: []
    )
    second = SimpleNamespace(
        connector_states=lambda _: {"docs": State("connected")},
        resources=lambda _: [Entry("resource", "docs://home", "Home", "docs")],
    )
    access.use(SimpleNamespace(engine=first))
    assert list(client.states(home)) == ["wiki"]
    assert [entry.label for entry in client.offered(home)] == ["wiki"]
    access.use(SimpleNamespace(engine=second))
    assert list(client.states(home)) == ["docs"]
    assert [entry.label for entry in client.offered(home)] == ["docs", "Home"]
    assert client.remove("wiki")
    assert client.read() == []

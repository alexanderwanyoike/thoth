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

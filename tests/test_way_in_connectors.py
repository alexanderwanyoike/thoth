from types import SimpleNamespace

import pytest

from thoth.way_in.in_process_connectors import InProcessConnectors


@pytest.mark.parametrize(
    ("method", "args", "delegated", "expected"),
    [
        ("read", (), (), []),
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

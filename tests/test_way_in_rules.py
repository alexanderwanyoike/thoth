from types import SimpleNamespace

import pytest

from thoth.saved_rules import SavedRule
from thoth.way_in.in_process_rules import InProcessRules


@pytest.mark.parametrize(
    ("method", "args", "delegated", "expected"),
    [
        ("rules", (), ("saved",), []),
        (
            "remove",
            (SavedRule("rule", "read", "notes", None),),
            ("saved", SavedRule("rule", "read", "notes", None)),
            None,
        ),
    ],
)
def test_rules_client_routes_each_call(method, args, delegated, expected) -> None:
    calls = []

    def action(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(**{method: action})
    client = InProcessRules(jobs, lambda: "saved")
    assert getattr(client, method)(*args) == expected
    assert calls == [delegated]

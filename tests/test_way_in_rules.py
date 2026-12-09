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


def test_saved_rule_client_uses_the_current_engine() -> None:
    first = SimpleNamespace(name="first")
    second = SimpleNamespace(name="second")
    current = [first]
    calls = []
    rule = SavedRule("rule", "read", "notes", None)
    jobs = SimpleNamespace(
        rules=lambda saved: calls.append(("read", saved)) or [rule],
        remove=lambda saved, removed: calls.append(("remove", saved, removed)),
    )
    client = InProcessRules(jobs, lambda: current[0])
    assert client.rules() == [rule]
    current[0] = second
    assert client.rules() == [rule]
    client.remove(rule)
    assert calls == [("read", first), ("read", second), ("remove", second, rule)]

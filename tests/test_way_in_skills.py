from pathlib import Path
from types import SimpleNamespace

import pytest

from thoth.proposals import Proposal
from thoth.way_in.in_process_skills import InProcessSkills


@pytest.mark.parametrize(
    ("method", "args", "delegated", "expected"),
    [
        ("skills", (Path("/home/tester"),), ("details", Path("/home/tester")), []),
        ("choice", ("review",), ("review",), "on"),
        ("offered", (Path("/home/tester"),), ("skills", Path("/home/tester")), []),
        ("choose", ("review", "off"), ("review", "off"), True),
        (
            "origin",
            ("review", Path("/home/tester")),
            ("review", Path("/home/tester")),
            "Yours",
        ),
        (
            "keep",
            (Proposal("review", "Review", "Read"),),
            (Proposal("review", "Review", "Read"),),
            None,
        ),
        (
            "decline",
            (Proposal("review", "Review", "Read"),),
            (Proposal("review", "Review", "Read"),),
            None,
        ),
        ("decided", ("review",), ("review",), True),
    ],
)
def test_skills_client_routes_each_call(method, args, delegated, expected) -> None:
    calls = []

    def action(*given):
        calls.append(given)
        return expected

    jobs = SimpleNamespace(**{method: action})
    client = InProcessSkills(jobs, lambda: "skills", lambda: "details")
    assert getattr(client, method)(*args) == expected
    assert calls == [delegated]

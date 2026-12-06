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


def test_skill_client_filters_off_skills_and_uses_the_current_engine() -> None:
    from osiris.platform import FakeFileSystem

    from thoth.bootstrap.engine_access import EngineAccess
    from thoth.bootstrap.not_connected import NotConnected
    from thoth.log import HarnessLog
    from thoth.picker import Entry
    from thoth.skill_rules import SkillInfo
    from thoth.tools import SkillJobs
    from thoth.tools.adapters.config_file import EngineConfigFile
    from thoth.tools.adapters.log_decisions import LogDecisions
    from thoth.tools.adapters.skill_shelf import FileSkillShelf

    home = Path("/home/tester")
    files = FakeFileSystem()
    config = EngineConfigFile(files, home)
    log = HarnessLog(files, home / "log.jsonl")
    access = EngineAccess(NotConnected())
    client = InProcessSkills(
        SkillJobs(config, FileSkillShelf(files, home), LogDecisions(log), home),
        lambda: access.current.engine,
        lambda: access.current.engine,
    )
    review = Entry("skill", "review", "review", "")
    report = Entry("skill", "report", "report", "")
    first_detail = SkillInfo("review", "Review", "", "/review", "")
    next_detail = SkillInfo("notes", "Notes", "", "/notes", "")
    first = SimpleNamespace(
        skills=lambda _: [review, report], skill_details=lambda _: [first_detail]
    )
    second = SimpleNamespace(
        skills=lambda _: [report], skill_details=lambda _: [next_detail]
    )
    access.use(SimpleNamespace(engine=first))
    assert client.choose("report", "off")
    assert client.offered(home) == [review]
    assert client.skills(home) == [first_detail]
    access.use(SimpleNamespace(engine=second))
    assert client.offered(home) == []
    assert client.skills(home) == [next_detail]

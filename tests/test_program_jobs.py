"""Trying, installing and fixing a Program are use cases in the programs
module. Each reports the card's status as it moves."""

from pathlib import Path

import pytest

from thoth.programs import (
    ProgramBusy,
    ProgramChange,
    ProgramJobs,
    ProgramState,
)

TIMER = Path("/home/tester/Code/timer")


class Builds:
    def __init__(self, fails: Exception | None = None) -> None:
        self.fails = fails
        self.installed: list[str] = []

    def prepare_try(self, name: str) -> tuple[list[str], Path]:
        if self.fails is not None:
            raise self.fails
        return ["./timer"], TIMER

    def install(self, name: str) -> str:
        self.installed.append(name)
        return "abc123"


class Reports:
    def __init__(self) -> None:
        self.reported: list[tuple[str, ProgramState]] = []

    def report(self, change: ProgramChange) -> None:
        self.reported.append((change.name, change.state))


def jobs(builds: Builds | None = None) -> tuple[ProgramJobs, Reports]:
    reports = Reports()
    return ProgramJobs(builds or Builds(), reports), reports


def test_a_busy_program_cannot_start_a_second_install() -> None:
    builds = Builds()
    subject, _ = jobs(builds)
    refused: list[str] = []

    def install_while_installing(name: str) -> str:
        with pytest.raises(ProgramBusy):
            subject.install(name)
        refused.append(name)
        return "abc123"

    builds.install = install_while_installing

    subject.install("timer")

    assert refused == ["timer"]


def test_an_install_shows_busy_then_ready() -> None:
    subject, reports = jobs()

    subject.install("timer")

    assert reports.reported == [
        ("timer", ProgramState(busy="Installing…")),
        ("timer", ProgramState()),
    ]
    assert subject.state("timer") == ProgramState()


def test_fixing_clears_the_problem_and_says_what_to_ask_osiris() -> None:
    """The request names the problem the card holds."""
    subject, reports = jobs(Builds(fails=RuntimeError("cargo: not found")))
    subject.prepare_try("timer")

    request = subject.fix("timer", "Timer")

    assert subject.state("timer") == ProgramState()
    assert reports.reported[-1] == ("timer", ProgramState())
    assert request == (
        "Timer failed to build or start:\n\n```\ncargo: not found\n```\n\n"
        "Please fix it."
    )


def test_any_busy_says_whether_a_job_runs() -> None:
    builds = Builds()
    subject, _ = jobs(builds)
    seen: list[bool] = []
    builds.install = lambda _name: seen.append(subject.any_busy()) or "abc123"

    subject.install("timer")

    assert seen == [True]
    assert subject.any_busy() is False


def test_fixing_a_program_that_is_not_failed_asks_nothing() -> None:
    """A Fix button drawn before the card's last change can be clicked once
    the problem is gone."""
    subject, reports = jobs()

    assert subject.fix("timer", "Timer") is None
    assert reports.reported == []


def test_fixing_a_busy_program_asks_nothing() -> None:
    """A Try started after the card was drawn makes the Program busy, with no
    problem left to fix."""
    builds = Builds()
    subject, _ = jobs(builds)
    answers: list[str | None] = []

    def fix_while_building(_name: str) -> tuple[list[str], Path]:
        answers.append(subject.fix("timer", "Timer"))
        return ["./timer"], TIMER

    builds.prepare_try = fix_while_building

    subject.prepare_try("timer")

    assert answers == [None]


def test_preparing_a_try_returns_the_launch_without_starting_it() -> None:
    subject, reports = jobs()

    plan = subject.prepare_try("timer")

    assert plan is not None
    assert (plan.argv, plan.folder) == (("./timer",), TIMER)
    assert plan.launch_id
    assert reports.reported == [("timer", ProgramState(busy="Building…"))]


def test_the_screen_reports_the_result_of_launching_a_prepared_program() -> None:
    subject, reports = jobs()
    plan = subject.prepare_try("timer")
    assert plan is not None
    assert subject.launched("timer", plan.launch_id, "not found")
    assert subject.state("timer") == ProgramState(problem="not found")
    assert reports.reported[-1] == ("timer", ProgramState(problem="not found"))
    plan = subject.prepare_try("timer")
    assert plan is not None
    assert subject.launched("timer", plan.launch_id, None)
    assert subject.state("timer") == ProgramState()


def test_preparing_a_failed_build_returns_no_launch() -> None:
    subject, reports = jobs(Builds(fails=RuntimeError("cargo: not found")))
    assert subject.prepare_try("timer") is None
    assert reports.reported[-1] == ("timer", ProgramState(problem="cargo: not found"))


def test_only_the_matching_prepared_launch_can_finish_its_job() -> None:
    builds = Builds()
    subject, _ = jobs(builds)

    def install(name: str) -> str:
        assert not subject.launched(name, "not-a-launch", None)
        assert subject.state(name).busy == "Installing…"
        return "commit"

    builds.install = install
    subject.install("timer")
    assert subject.state("timer") == ProgramState()

    first = subject.prepare_try("timer")
    assert first is not None
    assert subject.launched("timer", first.launch_id, None)
    assert not subject.launched("timer", first.launch_id, "duplicate")

    def prepare(name: str) -> tuple[list[str], Path]:
        assert not subject.launched(name, first.launch_id, None)
        return ["./timer"], TIMER

    builds.prepare_try = prepare
    second = subject.prepare_try("timer")
    assert second is not None
    assert second.launch_id != first.launch_id
    assert not subject.launched("timer", first.launch_id, "stale")
    assert subject.state("timer").busy == "Building…"
    assert subject.launched("timer", second.launch_id, "failed")
    assert subject.state("timer") == ProgramState(problem="failed")


def test_a_try_no_screen_reports_on_lets_the_program_go_after_a_while() -> None:
    """A Screen that dies or cannot launch never says how the try went; the
    card must not stay Building for good, nor hold every later upgrade."""
    now = [100.0]
    reports = Reports()
    jobs = ProgramJobs(Builds(), reports, clock=lambda: now[0])
    plan = jobs.prepare_try("timer")
    assert plan is not None
    assert jobs.any_busy()
    now[0] += 121
    assert not jobs.any_busy()
    assert jobs.state("timer") == ProgramState()
    assert reports.reported[-1] == ("timer", ProgramState())
    assert not jobs.launched("timer", plan.launch_id, None)

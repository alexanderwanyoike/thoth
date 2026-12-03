"""Trying, installing and fixing a Program are use cases in the programs
module. Each reports the card's status as it moves."""

from pathlib import Path

import pytest

from thoth.programs import LaunchFailed, ProgramBusy, ProgramJobs, ProgramState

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


class Launcher:
    def __init__(self, fails: str | None = None) -> None:
        self.fails = fails
        self.launched: list[tuple[list[str], Path]] = []

    def launch(self, argv: list[str], folder: Path) -> None:
        if self.fails is not None:
            raise LaunchFailed(self.fails)
        self.launched.append((argv, folder))


class Reports:
    def __init__(self) -> None:
        self.reported: list[tuple[str, ProgramState]] = []

    def report(self, name: str, state: ProgramState) -> None:
        self.reported.append((name, state))


def jobs(
    builds: Builds | None = None, launcher: Launcher | None = None
) -> tuple[ProgramJobs, Reports, list[str]]:
    reports, asked = Reports(), []
    return (
        ProgramJobs(builds or Builds(), launcher or Launcher(), reports, asked.append),
        reports,
        asked,
    )


def test_a_busy_program_cannot_start_a_second_install() -> None:
    builds = Builds()
    subject, _, _ = jobs(builds)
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
    subject, reports, _ = jobs()

    subject.install("timer")

    assert reports.reported == [
        ("timer", ProgramState(busy="Installing…")),
        ("timer", ProgramState()),
    ]
    assert subject.state("timer") == ProgramState()


def test_trying_builds_then_launches_in_its_folder() -> None:
    launcher = Launcher()
    subject, reports, _ = jobs(launcher=launcher)

    subject.try_program("timer")

    assert launcher.launched == [(["./timer"], TIMER)]
    assert reports.reported[0] == ("timer", ProgramState(busy="Building…"))


def test_a_build_that_fails_keeps_its_problem_on_the_card() -> None:
    subject, _, _ = jobs(Builds(fails=RuntimeError("cargo: not found")))

    subject.try_program("timer")

    assert subject.state("timer") == ProgramState(problem="cargo: not found")


def test_a_program_that_cannot_start_keeps_why_on_the_card() -> None:
    subject, _, _ = jobs(launcher=Launcher(fails="No such file"))

    subject.try_program("timer")

    assert subject.state("timer") == ProgramState(problem="No such file")


def test_fixing_clears_the_problem_and_asks_osiris_to_fix_it() -> None:
    subject, reports, asked = jobs(Builds(fails=RuntimeError("cargo: not found")))
    subject.try_program("timer")

    subject.fix("timer", "Timer", "cargo: not found")

    assert subject.state("timer") == ProgramState()
    assert reports.reported[-1] == ("timer", ProgramState())
    assert asked == [
        "Timer failed to build or start:\n\n```\ncargo: not found\n```\n\n"
        "Please fix it."
    ]


def test_any_busy_says_whether_a_job_runs() -> None:
    builds = Builds()
    subject, _, _ = jobs(builds)
    seen: list[bool] = []
    builds.install = lambda _name: seen.append(subject.any_busy()) or "abc123"

    subject.install("timer")

    assert seen == [True]
    assert subject.any_busy() is False

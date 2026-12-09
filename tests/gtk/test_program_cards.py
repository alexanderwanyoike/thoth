"""A Program's card under the answer that made it, and what Try and Install do
through the jobs they are given."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace

import pytest
from gi.repository import Adw, Gtk

from thoth.programs import NoSuchProgram, ProgramState
from thoth.ui.drawer import WIDTH
from thoth.ui.program_card import ProgramCard
from thoth.ui.program_cards import ProgramCards

from .conftest import texts
from .test_program_card import program


def cards() -> tuple[ProgramCards, SimpleNamespace]:
    """The cards over one Program, pomodoro; work runs at once and each job
    records the Program it was given."""
    jobs = SimpleNamespace(tried=[], installed=[])
    jobs.state = lambda _name: ProgramState()
    jobs.try_program = jobs.tried.append
    jobs.install = jobs.installed.append

    def at_once(work: Callable[[], object], done: Callable[[object], None]) -> None:
        done(work())

    def label_of(name: str) -> str:
        if name != "pomodoro":
            raise NoSuchProgram(name)
        return program().label

    programs = SimpleNamespace(programs=lambda: [program()], label_of=label_of)
    return ProgramCards(
        jobs,
        host=SimpleNamespace(
            programs=lambda: programs, window=Gtk.Box, launcher=SimpleNamespace()
        ),
        background=at_once,
        ask=lambda _request: None,
    ), jobs


def test_a_program_in_code_has_its_card() -> None:
    program_cards, _ = cards()
    assert isinstance(program_cards.card("pomodoro"), ProgramCard)


def test_a_program_no_longer_in_code_says_so() -> None:
    program_cards, _ = cards()
    assert texts(program_cards.card("timer")) == ["timer is no longer in ~/Code"]


def test_try_runs_the_program_through_its_job() -> None:
    program_cards, jobs = cards()
    program_cards.try_program("pomodoro")
    assert jobs.tried == ["pomodoro"]


@pytest.mark.parametrize(("response", "installed"), [
    ("install", ["pomodoro"]),
    ("cancel", []),
])  # fmt: skip
def test_install_asks_first_and_installs_only_on_yes(
    monkeypatch: pytest.MonkeyPatch, response: str, installed: list[str]
) -> None:
    shown: list[Adw.AlertDialog] = []
    monkeypatch.setattr(
        Adw.AlertDialog, "present", lambda dialog, _parent: shown.append(dialog)
    )
    program_cards, jobs = cards()
    program_cards.install_program("pomodoro")
    (dialog,) = shown
    assert dialog.get_heading() == "Install Pomodoro?"
    dialog.emit("response", response)
    assert jobs.installed == installed


def test_a_stale_fix_for_a_program_gone_from_code_asks_nothing() -> None:
    """Its card was drawn before the folder went; the button is still there."""
    program_cards, jobs = cards()
    jobs.fixed = []
    jobs.fix = lambda name, _label: jobs.fixed.append(name)
    program_cards.fix_program("timer")
    assert jobs.fixed == []


def test_a_stale_install_for_a_program_gone_from_code_asks_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    shown: list[Adw.AlertDialog] = []
    monkeypatch.setattr(
        Adw.AlertDialog, "present", lambda dialog, _parent: shown.append(dialog)
    )
    program_cards, _ = cards()
    program_cards.install_program("timer")
    assert shown == []


def test_install_and_fix_read_only_their_own_program(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A Program elsewhere in ~/Code with a broken manifest stops a listing
    of all; Install and Fix of this one go on."""
    shown: list[Adw.AlertDialog] = []
    monkeypatch.setattr(
        Adw.AlertDialog, "present", lambda dialog, _parent: shown.append(dialog)
    )
    jobs = SimpleNamespace(fixed=[], state=lambda _name: ProgramState())
    jobs.fix = lambda name, label: jobs.fixed.append((name, label))

    def broken() -> list[object]:
        raise RuntimeError("another Program's manifest does not parse")

    catalog = SimpleNamespace(programs=broken, label_of=lambda _name: "Pomodoro")
    program_cards = ProgramCards(
        jobs,
        host=SimpleNamespace(
            programs=lambda: catalog, window=Gtk.Box, launcher=SimpleNamespace()
        ),
        background=lambda work, done: done(work()),
        ask=lambda _request: None,
    )
    program_cards.install_program("pomodoro")
    program_cards.fix_program("pomodoro")
    assert [dialog.get_heading() for dialog in shown] == ["Install Pomodoro?"]
    assert jobs.fixed == [("pomodoro", "Pomodoro")]


def test_a_long_name_no_longer_in_code_fits_the_narrow_drawer() -> None:
    program_cards, _ = cards()
    long = program_cards.card(
        "countdownforfocussessionswithbreaksbetweenlongstretchesofworkandrest"
    )
    assert long.measure(Gtk.Orientation.HORIZONTAL, -1)[0] < WIDTH


@pytest.mark.parametrize("problem", [None, "not found"])
def test_try_launches_in_the_window_and_reports_its_result(problem: str | None) -> None:
    from pathlib import Path

    from thoth.programs import LaunchFailed, PreparedProgram

    folder = Path("/tmp/timer")
    plan = PreparedProgram(("./timer",), folder, "launch_1")
    launched, results = [], []

    def launch(argv, directory) -> None:
        launched.append((argv, directory))
        if problem is not None:
            raise LaunchFailed(problem)

    client = SimpleNamespace(
        try_program=lambda _: plan,
        launched=lambda name, launch_id, why: results.append((name, launch_id, why)),
    )
    cards = ProgramCards(
        client,
        host=SimpleNamespace(launcher=SimpleNamespace(launch=launch)),
        background=lambda work, done: done(work()),
        ask=lambda _: None,
    )
    cards.try_program("timer")
    assert launched == [(["./timer"], folder)]
    assert results == [("timer", "launch_1", problem)]

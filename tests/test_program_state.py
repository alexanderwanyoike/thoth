"""A Program card's status moves only as a build or an install allows: ready,
busy with a reason, or failed with a problem."""

import pytest

from thoth.programs import ProgramBusy, ProgramState


def test_a_busy_program_cannot_start_a_second_job() -> None:
    installing = ProgramState().started("Installing…")

    with pytest.raises(ProgramBusy):
        installing.started("Installing…")


def test_a_job_that_ends_well_leaves_the_program_ready() -> None:
    assert ProgramState().started("Building…").finished() == ProgramState()


def test_a_job_that_fails_keeps_its_problem() -> None:
    failed = ProgramState().started("Building…").failed("cargo: not found")

    assert failed.problem == "cargo: not found"
    assert failed.busy is None


def test_starting_again_clears_the_last_problem() -> None:
    failed = ProgramState().started("Building…").failed("cargo: not found")

    assert failed.started("Building…") == ProgramState(busy="Building…")


def test_fixing_clears_the_problem() -> None:
    failed = ProgramState().started("Building…").failed("cargo: not found")

    assert failed.fixed() == ProgramState()


def test_only_a_busy_program_can_finish_or_fail() -> None:
    with pytest.raises(ValueError):
        ProgramState().finished()
    with pytest.raises(ValueError):
        ProgramState().failed("cargo: not found")


def test_a_program_cannot_be_busy_and_failed_at_once() -> None:
    with pytest.raises(ValueError):
        ProgramState(busy="Building…", problem="cargo: not found")


def test_only_a_failed_program_can_be_fixed() -> None:
    with pytest.raises(ValueError):
        ProgramState().fixed()

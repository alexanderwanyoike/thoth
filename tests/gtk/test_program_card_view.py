"""The Program card's presenter decides what the card shows; the card only
draws it."""

from osiris.programs.programs import State

from thoth.programs import ProgramState
from thoth.ui.program_card_view import ProgramCardView, card_view


def test_a_program_not_installed_offers_install() -> None:
    assert card_view(State.NOT_INSTALLED, ProgramState()) == ProgramCardView(
        install="Install", actions_on=True, busy=None, problem=None
    )


def test_a_program_with_a_newer_commit_offers_update() -> None:
    assert card_view(State.OUT_OF_DATE, ProgramState()).install == "Update"


def test_an_installed_program_offers_no_install() -> None:
    assert card_view(State.UP_TO_DATE, ProgramState()).install is None


def test_a_busy_program_turns_its_actions_off_and_says_why() -> None:
    view = card_view(State.NOT_INSTALLED, ProgramState(busy="Installing…"))

    assert view.actions_on is False
    assert view.busy == "Installing…"


def test_a_failed_program_shows_its_problem() -> None:
    view = card_view(State.NOT_INSTALLED, ProgramState(problem="cargo: not found"))

    assert view.problem == "cargo: not found"
    assert view.actions_on is True

"""Skills Osiris proposes (#154), as the App handles them: on the answer that
proposed them, written only when the person keeps one."""

from __future__ import annotations

from tests.test_harness import HOME
from thoth.engine import Finished
from thoth.proposals import Proposal, skill_path

from .test_side_by_side import app, asked, heard

TIDY = Proposal("tidy-imports", "Sort imports", "Run ruff.")


def proposed(stand_in) -> None:
    stand_in.log.write(
        "proposed-skill",
        name=TIDY.name,
        description=TIDY.description,
        body=TIDY.body,
    )


def test_an_answer_that_proposed_a_skill_carries_the_proposal() -> None:
    stand_in, _engine = app()
    conversation = asked(stand_in, "tidy my imports")
    proposed(stand_in)
    heard(stand_in, Finished(stand_in.harness.session or ""))
    assert conversation.turns[-1].proposals == [TIDY]


def test_a_kept_proposal_is_written_as_a_skill_and_the_choice_logged() -> None:
    stand_in, _engine = app()
    files = stand_in.files
    stand_in.proposal_cards.keep(TIDY)
    assert files.exists(skill_path(HOME, TIDY))
    assert stand_in.log.decided() == {"tidy-imports": True}


def test_a_declined_proposal_writes_nothing_and_the_choice_is_logged() -> None:
    stand_in, _engine = app()
    files = stand_in.files
    stand_in.proposal_cards.decline(TIDY)
    assert not files.exists(skill_path(HOME, TIDY))
    assert stand_in.log.decided() == {"tidy-imports": False}


def test_a_proposal_decided_before_shows_what_was_chosen_not_the_buttons() -> None:
    from gi.repository import Gtk

    from .conftest import texts, widgets

    stand_in, _engine = app()
    stand_in.proposal_cards.keep(TIDY)
    card = stand_in.proposal_cards.card(TIDY)
    assert not [w for w in widgets(card) if isinstance(w, Gtk.Button)]
    assert "Kept among your skills" in texts(card)


def test_each_button_on_a_proposals_card_does_what_it_says() -> None:
    from gi.repository import Gtk

    from .conftest import widgets

    def press(label: str) -> dict[str, bool]:
        stand_in, _engine = app()
        card = stand_in.proposal_cards.card(TIDY)
        button = next(
            w
            for w in widgets(card)
            if isinstance(w, Gtk.Button) and w.get_label() == label
        )
        button.emit("clicked")
        return stand_in.log.decided()

    assert press("Keep it") == {"tidy-imports": True}
    assert press("No thanks") == {"tidy-imports": False}

"""What a proposed skill's card says once the person has chosen, decided
without GTK (#154)."""

from __future__ import annotations

import pytest

from thoth.ui.proposal_presenter import outcome


@pytest.mark.parametrize(
    ("decided", "said"),
    [(True, "Kept among your skills"), (False, "Not kept"), (None, None)],
)
def test_the_card_says_what_was_chosen_or_offers_the_choice(
    *, decided: bool | None, said: str | None
) -> None:
    assert outcome(decided) == said

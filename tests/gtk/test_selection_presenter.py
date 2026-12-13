"""A passage starts and ends partway through the rendered text."""

import pytest

from thoth.ui.selection_presenter import Break, Position, passage


@pytest.mark.parametrize(("anchor", "cursor"), [((0, 5), (2, 3)), ((2, 3), (0, 5))])
def test_highlights_match_the_copy(anchor: Position, cursor: Position) -> None:
    parts = [
        ("Pack café", Break.BLOCK),
        ("•", Break.BLOCK),
        ("Tea bags", Break.AFTER_MARKER),
    ]

    text, highlights = passage(anchor, cursor, parts.__getitem__)

    assert text == "café\n\n• Tea"
    assert highlights == {0: (5, 9), 1: (0, 1), 2: (0, 3)}

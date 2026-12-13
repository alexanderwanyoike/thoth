"""A model reference and its effort level."""

from __future__ import annotations

import pytest

from thoth.engine import ModelRef

SOL = ModelRef("openai", "gpt-6.2-sol")


def test_a_level_the_model_lists_is_kept() -> None:
    assert SOL.at("high").within(("low", "high")) == SOL.at("high")


@pytest.mark.parametrize(
    "level",
    [
        # opencode dropped it since it was saved.
        "xhigh",
        # A hand edit of the settings file: ids are matched exactly.
        "High",
        "high, low",
    ],
)
def test_a_level_the_model_does_not_list_is_its_default(level: str) -> None:
    assert SOL.at(level).within(("low", "high")) == SOL


def test_a_model_with_no_levels_keeps_none() -> None:
    assert SOL.at("high").within(()) == SOL

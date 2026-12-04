"""Engines register in the composition root by name (Thoth ADR 0003), so a
second Engine is one more entry and no other change."""

import pytest

from thoth.bootstrap.engines import UnknownEngine, engine_named
from thoth.bootstrap.opencode import opencode_connector


def test_an_engine_is_found_by_its_name() -> None:
    assert engine_named("opencode") is opencode_connector


def test_an_engine_not_registered_is_refused_with_those_that_are() -> None:
    with pytest.raises(UnknownEngine, match=r"claude-code.*opencode"):
        engine_named("claude-code")

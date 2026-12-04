"""Engines register in the composition root by name (Thoth ADR 0003), so a
second Engine is one more entry and no other change."""

from thoth.bootstrap.engines import ENGINES
from thoth.bootstrap.opencode import opencode_connector


def test_an_engine_is_found_by_its_name() -> None:
    assert ENGINES["opencode"] is opencode_connector

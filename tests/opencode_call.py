"""A tool call as the opencode adapter reports it, its Osiris fields filled."""

from __future__ import annotations

from thoth.engine import ToolCalled
from thoth.engine.adapters.opencode.fields import fields_of


def opencode_call(
    session: str, call: str, given: dict[str, object], executed: bool, name: str = ""
) -> ToolCalled:
    return ToolCalled(session, call, given, executed, name, fields_of(given))

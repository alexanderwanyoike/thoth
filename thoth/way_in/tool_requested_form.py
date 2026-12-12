from typing import Literal

from thoth.engine import ToolRequested
from thoth.way_in.typed_form import TypedForm


class ToolRequestedForm(TypedForm[Literal["tool_requested"]]):
    session: str
    request: str
    action: str
    resources: list[str]
    call: str
    patterns: list[str]
    always: bool


def encode_tool_requested(event: ToolRequested) -> ToolRequestedForm:
    return {
        "type": "tool_requested",
        "session": event.session,
        "request": event.request,
        "action": event.action,
        "resources": list(event.resources),
        "call": event.call,
        "patterns": list(event.patterns),
        "always": event.always,
    }


def decode_tool_requested(form: ToolRequestedForm) -> ToolRequested:
    return ToolRequested(
        form["session"],
        form["request"],
        form["action"],
        tuple(form["resources"]),
        form["call"],
        tuple(form["patterns"]),
        form["always"],
    )

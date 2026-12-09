from typing import Literal

from thoth.engine import ToolCalled
from thoth.way_in.typed_form import TypedForm


class ToolCalledForm(TypedForm[Literal["tool_called"]]):
    session: str
    call: str
    input: dict[str, object]
    executed: bool
    name: str


def encode_tool_called(event: ToolCalled) -> ToolCalledForm:
    return {
        "type": "tool_called",
        "session": event.session,
        "call": event.call,
        "input": event.input,
        "executed": event.executed,
        "name": event.name,
    }


def decode_tool_called(form: ToolCalledForm) -> ToolCalled:
    return ToolCalled(
        form["session"], form["call"], form["input"], form["executed"], form["name"]
    )

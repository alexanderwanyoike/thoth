from typing import Literal

from thoth.engine import ToolCalled
from thoth.way_in.action_fields_form import (
    ActionFieldsForm,
    decode_action_fields,
    encode_action_fields,
)
from thoth.way_in.typed_form import TypedForm


class ToolCalledForm(TypedForm[Literal["tool_called"]]):
    session: str
    call: str
    input: dict[str, object]
    executed: bool
    name: str
    fields: ActionFieldsForm


def encode_tool_called(event: ToolCalled) -> ToolCalledForm:
    return {
        "type": "tool_called",
        "session": event.session,
        "call": event.call,
        "input": event.input,
        "executed": event.executed,
        "name": event.name,
        "fields": encode_action_fields(event.fields, event.input),
    }


def decode_tool_called(form: ToolCalledForm) -> ToolCalled:
    return ToolCalled(
        form["session"],
        form["call"],
        form["input"],
        form["executed"],
        form["name"],
        decode_action_fields(form["fields"], form["input"]),
    )

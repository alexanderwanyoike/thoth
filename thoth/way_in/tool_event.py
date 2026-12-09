from thoth.engine import ToolCalled, ToolFinished, ToolRequested
from thoth.way_in.tool_called_form import (
    ToolCalledForm,
    decode_tool_called,
    encode_tool_called,
)
from thoth.way_in.tool_finished_form import (
    ToolFinishedForm,
    decode_tool_finished,
    encode_tool_finished,
)
from thoth.way_in.tool_requested_form import (
    ToolRequestedForm,
    decode_tool_requested,
    encode_tool_requested,
)

type ToolChange = ToolCalled | ToolRequested | ToolFinished
type ToolEventForm = ToolCalledForm | ToolRequestedForm | ToolFinishedForm


def encode_tool(event: ToolChange) -> ToolEventForm:
    if isinstance(event, ToolCalled):
        return encode_tool_called(event)
    if isinstance(event, ToolRequested):
        return encode_tool_requested(event)
    return encode_tool_finished(event)


def decode_tool(form: ToolEventForm) -> ToolChange:
    if form["type"] == "tool_called":
        return decode_tool_called(form)
    if form["type"] == "tool_requested":
        return decode_tool_requested(form)
    return decode_tool_finished(form)

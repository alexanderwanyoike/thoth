from typing import Literal

from thoth.engine import ToolRequested
from thoth.way_in.request_fields import RequestFields, decode_request, encode_request
from thoth.way_in.typed_form import TypedForm


class ToolRequestedForm(TypedForm[Literal["tool_requested"]], RequestFields):
    pass


def encode_tool_requested(event: ToolRequested) -> ToolRequestedForm:
    return {"type": "tool_requested", **encode_request(event)}


def decode_tool_requested(form: ToolRequestedForm) -> ToolRequested:
    return ToolRequested(*decode_request(form))

from typing import Literal

from thoth.engine import ToolFinished
from thoth.way_in.typed_form import TypedForm


class ToolFinishedForm(TypedForm[Literal["tool_finished"]]):
    session: str
    call: str
    output: str
    error: str
    exit: int | None


def encode_tool_finished(event: ToolFinished) -> ToolFinishedForm:
    return {
        "type": "tool_finished",
        "session": event.session,
        "call": event.call,
        "output": event.output,
        "error": event.error,
        "exit": event.exit,
    }


def decode_tool_finished(form: ToolFinishedForm) -> ToolFinished:
    return ToolFinished(
        form["session"], form["call"], form["output"], form["error"], form["exit"]
    )

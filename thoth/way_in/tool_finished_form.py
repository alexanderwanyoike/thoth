from typing import Literal, NotRequired

from thoth.engine import ToolFinished
from thoth.way_in.attachment import AttachmentForm, attachments_in, encode_attachment
from thoth.way_in.typed_form import TypedForm


class ToolFinishedForm(TypedForm[Literal["tool_finished"]]):
    session: str
    call: str
    output: str
    error: str
    exit: int | None
    #: The kept files, never the bytes. Left out by a service from before
    #: tools' pictures were shown.
    shown: NotRequired[list[AttachmentForm]]


def encode_tool_finished(event: ToolFinished) -> ToolFinishedForm:
    return {
        "type": "tool_finished",
        "session": event.session,
        "call": event.call,
        "output": event.output,
        "error": event.error,
        "exit": event.exit,
        "shown": [encode_attachment(picture) for picture in event.shown],
    }


def decode_tool_finished(form: ToolFinishedForm) -> ToolFinished:
    return ToolFinished(
        form["session"],
        form["call"],
        form["output"],
        form["error"],
        form["exit"],
        shown=attachments_in(form.get("shown", [])),
    )

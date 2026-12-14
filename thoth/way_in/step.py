from typing import Literal, NotRequired

from thoth.activity import Step
from thoth.way_in.action_fields_form import (
    ActionFieldsForm,
    decode_action_fields,
    encode_action_fields,
)
from thoth.way_in.attachment import AttachmentForm, attachments_in, encode_attachment
from thoth.way_in.typed_form import TypedForm


class StepForm(TypedForm[Literal["step"]]):
    action: str
    resources: list[str]
    allowed: bool
    call: str
    input: dict[str, object] | None
    output: str
    error: str
    exit: int | None
    refused_by: str
    fields: ActionFieldsForm
    #: Left out by a service from before tools' pictures were shown.
    pictures: NotRequired[list[AttachmentForm]]


def encode_step(step: Step) -> StepForm:
    return {
        "type": "step",
        "action": step.action,
        "resources": list(step.resources),
        "allowed": step.allowed,
        "call": step.call,
        "input": dict(step.input) if step.input is not None else None,
        "output": step.output,
        "error": step.error,
        "exit": step.exit,
        "refused_by": step.refused_by,
        "fields": encode_action_fields(step.fields, step.input or {}),
        "pictures": [encode_attachment(picture) for picture in step.pictures],
    }


def decode_step(form: StepForm) -> Step:
    return Step(
        action=form["action"],
        resources=tuple(form["resources"]),
        allowed=form["allowed"],
        call=form["call"],
        input=form["input"],
        output=form["output"],
        error=form["error"],
        exit=form["exit"],
        refused_by=form["refused_by"],
        fields=decode_action_fields(form["fields"], form["input"] or {}),
        pictures=attachments_in(form.get("pictures", [])),
    )

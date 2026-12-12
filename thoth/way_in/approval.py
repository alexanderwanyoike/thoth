from typing import Literal

from thoth.permissions import Asking
from thoth.way_in.typed_form import TypedForm


class ApprovalForm(TypedForm[Literal["approval"]]):
    session: str
    request: str
    action: str
    resources: list[str]
    call: str
    patterns: list[str]
    always: bool


def encode_approval(approval: Asking) -> ApprovalForm:
    return {
        "type": "approval",
        "session": approval.session,
        "request": approval.request,
        "action": approval.action,
        "resources": list(approval.resources),
        "call": approval.call,
        "patterns": list(approval.patterns),
        "always": approval.always,
    }


def decode_approval(form: ApprovalForm) -> Asking:
    return Asking(
        form["session"],
        form["request"],
        form["action"],
        tuple(form["resources"]),
        form["call"],
        tuple(form["patterns"]),
        form["always"],
    )

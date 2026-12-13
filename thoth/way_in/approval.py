from typing import Literal, NotRequired

from thoth.permissions import Asking
from thoth.way_in.typed_form import TypedForm


class ApprovalForm(TypedForm[Literal["approval"]]):
    session: str
    request: str
    action: str
    resources: list[str]
    call: str
    patterns: list[str]
    child: NotRequired[bool]


def encode_approval(approval: Asking) -> ApprovalForm:
    form: ApprovalForm = {
        "type": "approval",
        "session": approval.session,
        "request": approval.request,
        "action": approval.action,
        "resources": list(approval.resources),
        "call": approval.call,
        "patterns": list(approval.patterns),
    }
    if approval.child:
        form["child"] = True
    return form


def decode_approval(form: ApprovalForm) -> Asking:
    return Asking(
        form["session"],
        form["request"],
        form["action"],
        tuple(form["resources"]),
        form["call"],
        tuple(form["patterns"]),
        child=form.get("child", False),
    )

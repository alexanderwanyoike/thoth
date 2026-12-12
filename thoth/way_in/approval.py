from typing import Literal

from thoth.permissions import Asking
from thoth.way_in.request_fields import RequestFields, decode_request, encode_request
from thoth.way_in.typed_form import TypedForm


class ApprovalForm(TypedForm[Literal["approval"]], RequestFields):
    pass


def encode_approval(approval: Asking) -> ApprovalForm:
    return {"type": "approval", **encode_request(approval)}


def decode_approval(form: ApprovalForm) -> Asking:
    return Asking(*decode_request(form))

from typing import Literal

from thoth.way_in.approval import ApprovalForm
from thoth.way_in.step import StepForm
from thoth.way_in.typed_form import TypedForm


class QueuedApprovalForm(TypedForm[Literal["queued_approval"]]):
    approval: ApprovalForm
    step: StepForm

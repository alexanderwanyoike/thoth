from typing import Literal

from thoth.engine import PlanUsed
from thoth.way_in.typed_form import TypedForm


class PlanUsedForm(TypedForm[Literal["plan_used"]]):
    session: str
    window: str
    used: float
    resets: float


def encode_plan_used(event: PlanUsed) -> PlanUsedForm:
    return {
        "type": "plan_used",
        "session": event.session,
        "window": event.window,
        "used": event.used,
        "resets": event.resets,
    }


def decode_plan_used(form: PlanUsedForm) -> PlanUsed:
    return PlanUsed(form["session"], form["window"], form["used"], form["resets"])

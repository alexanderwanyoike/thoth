from thoth.conversations import AnswerRecorded
from thoth.engine import Answered, Delivered, PlanUsed, Text
from thoth.way_in.answer_recorded_form import (
    AnswerRecordedForm,
    decode_answer_recorded,
    encode_answer_recorded,
)
from thoth.way_in.answered_form import AnsweredForm, decode_answered, encode_answered
from thoth.way_in.delivered_form import (
    DeliveredForm,
    decode_delivered,
    encode_delivered,
)
from thoth.way_in.plan_used_form import (
    PlanUsedForm,
    decode_plan_used,
    encode_plan_used,
)
from thoth.way_in.text_form import TextForm, decode_text, encode_text

type AnswerChange = Text | Delivered | Answered | AnswerRecorded | PlanUsed
type AnswerEventForm = (
    TextForm | DeliveredForm | AnsweredForm | AnswerRecordedForm | PlanUsedForm
)


def encode_answer(event: AnswerChange) -> AnswerEventForm:
    if isinstance(event, Text):
        return encode_text(event)
    if isinstance(event, Delivered):
        return encode_delivered(event)
    if isinstance(event, Answered):
        return encode_answered(event)
    if isinstance(event, PlanUsed):
        return encode_plan_used(event)
    return encode_answer_recorded(event)


def decode_answer(form: AnswerEventForm) -> AnswerChange:
    if form["type"] == "text":
        return decode_text(form)
    if form["type"] == "delivered":
        return decode_delivered(form)
    if form["type"] == "answered":
        return decode_answered(form)
    if form["type"] == "plan_used":
        return decode_plan_used(form)
    return decode_answer_recorded(form)

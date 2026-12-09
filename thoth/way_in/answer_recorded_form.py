from typing import Literal

from thoth.conversations import AnswerRecorded
from thoth.way_in.typed_form import TypedForm


class AnswerRecordedForm(TypedForm[Literal["answer_recorded"]]):
    session: str


def encode_answer_recorded(event: AnswerRecorded) -> AnswerRecordedForm:
    return {
        "type": "answer_recorded",
        "session": event.session,
    }


def decode_answer_recorded(form: AnswerRecordedForm) -> AnswerRecorded:
    return AnswerRecorded(form["session"])

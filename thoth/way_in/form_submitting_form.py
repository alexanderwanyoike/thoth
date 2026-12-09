from typing import Literal

from thoth.conversations import FormSubmitting
from thoth.way_in.typed_form import TypedForm


class FormSubmittingForm(TypedForm[Literal["form_submitting"]]):
    session: str
    form: str


def encode_form_submitting(change: FormSubmitting) -> FormSubmittingForm:
    return {"type": "form_submitting", "session": change.session, "form": change.form}


def decode_form_submitting(form: FormSubmittingForm) -> FormSubmitting:
    return FormSubmitting(form["session"], form["form"])

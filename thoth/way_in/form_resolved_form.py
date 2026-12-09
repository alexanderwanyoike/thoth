from typing import Literal

from thoth.conversations import FormResolved
from thoth.way_in.form import CardForm, decode_form, encode_form
from thoth.way_in.typed_form import TypedForm


class FormResolvedForm(TypedForm[Literal["form_resolved"]]):
    form: CardForm
    why: str | None


def encode_form_resolved(change: FormResolved) -> FormResolvedForm:
    return {
        "type": "form_resolved",
        "form": encode_form(change.form),
        "why": change.why,
    }


def decode_form_resolved(form: FormResolvedForm) -> FormResolved:
    return FormResolved(decode_form(form["form"]), form["why"])

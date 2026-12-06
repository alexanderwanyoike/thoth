from typing import Literal

from thoth.engine import FormAsked
from thoth.way_in.field import FieldForm, decode_field, encode_field
from thoth.way_in.typed_form import TypedForm


class CardForm(TypedForm[Literal["form"]]):
    session: str
    form: str
    fields: list[FieldForm]


def encode_form(card: FormAsked) -> CardForm:
    return {
        "type": "form",
        "session": card.session,
        "form": card.form,
        "fields": [encode_field(field) for field in card.fields],
    }


def decode_form(form: CardForm) -> FormAsked:
    return FormAsked(
        form["session"],
        form["form"],
        tuple(decode_field(field) for field in form["fields"]),
    )

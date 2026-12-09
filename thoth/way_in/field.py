from typing import Literal

from thoth.engine import FormField
from thoth.way_in.choice import ChoiceForm, decode_choice, encode_choice
from thoth.way_in.typed_form import TypedForm


class FieldForm(TypedForm[Literal["field"]]):
    key: str
    title: str
    text: str
    choices: list[ChoiceForm]
    multiple: bool
    custom: bool


def encode_field(field: FormField) -> FieldForm:
    return {
        "type": "field",
        "key": field.key,
        "title": field.title,
        "text": field.text,
        "choices": [encode_choice(choice) for choice in field.choices],
        "multiple": field.multiple,
        "custom": field.custom,
    }


def decode_field(form: FieldForm) -> FormField:
    return FormField(
        form["key"],
        form["title"],
        form["text"],
        tuple(decode_choice(choice) for choice in form["choices"]),
        form["multiple"],
        form["custom"],
    )

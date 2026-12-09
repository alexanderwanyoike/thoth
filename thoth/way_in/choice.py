from typing import Literal

from thoth.engine import Choice
from thoth.way_in.typed_form import TypedForm


class ChoiceForm(TypedForm[Literal["choice"]]):
    value: str
    label: str
    description: str


def encode_choice(choice: Choice) -> ChoiceForm:
    return {
        "type": "choice",
        "value": choice.value,
        "label": choice.label,
        "description": choice.description,
    }


def decode_choice(form: ChoiceForm) -> Choice:
    return Choice(form["value"], form["label"], form["description"])

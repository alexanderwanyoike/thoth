from typing import Literal

from thoth.engine import Answered
from thoth.way_in.model import ModelForm, decode_model, encode_model
from thoth.way_in.tokens import TokensForm, decode_tokens, encode_tokens
from thoth.way_in.typed_form import TypedForm


class AnsweredForm(TypedForm[Literal["answered"]]):
    session: str
    model: ModelForm
    tokens: TokensForm
    cost: float


def encode_answered(event: Answered) -> AnsweredForm:
    return {
        "type": "answered",
        "session": event.session,
        "model": encode_model(event.model),
        "tokens": encode_tokens(event.tokens),
        "cost": event.cost,
    }


def decode_answered(form: AnsweredForm) -> Answered:
    return Answered(
        form["session"],
        decode_model(form["model"]),
        decode_tokens(form["tokens"]),
        form["cost"],
    )

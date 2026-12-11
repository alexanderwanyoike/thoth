from typing import Literal

from thoth.engine import ModelRef
from thoth.way_in.typed_form import TypedForm


class ModelForm(TypedForm[Literal["model"]]):
    provider: str
    model: str
    engine: str


def encode_model(model: ModelRef) -> ModelForm:
    return {
        "type": "model",
        "provider": model.provider,
        "model": model.model,
        "engine": model.engine,
    }


def decode_model(form: ModelForm) -> ModelRef:
    return ModelRef(form["provider"], form["model"], form["engine"])

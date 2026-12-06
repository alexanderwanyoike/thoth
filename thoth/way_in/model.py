from typing import Literal, TypedDict

from thoth.engine import ModelRef


class ModelForm(TypedDict):
    type: Literal["model"]
    provider: str
    model: str


def encode_model(model: ModelRef) -> ModelForm:
    return {"type": "model", "provider": model.provider, "model": model.model}


def decode_model(form: ModelForm) -> ModelRef:
    return ModelRef(form["provider"], form["model"])

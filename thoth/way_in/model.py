from typing import Literal

from thoth.engine import ModelRef
from thoth.way_in.typed_form import TypedForm


class ModelForm(TypedForm[Literal["model"]]):
    provider: str
    model: str
    variant: str | None


def encode_model(model: ModelRef) -> ModelForm:
    return {
        "type": "model",
        "provider": model.provider,
        "model": model.model,
        "variant": model.variant,
    }


def decode_model(form: ModelForm) -> ModelRef:
    return ModelRef(form["provider"], form["model"], form["variant"])

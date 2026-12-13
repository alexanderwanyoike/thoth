"""opencode's model reference, ``{providerID, id, variant?}``, as a ModelRef."""

from __future__ import annotations

from typing import Any

from thoth.engine import ModelRef


def reference(model: ModelRef) -> dict[str, str]:
    """opencode's model reference, whose variant left out is the default."""
    named = {"providerID": model.provider, "id": model.model}
    return named if model.variant is None else {**named, "variant": model.variant}


def model_ref(named: dict[str, Any]) -> ModelRef:
    return ModelRef(named["providerID"], named["id"], named.get("variant"))

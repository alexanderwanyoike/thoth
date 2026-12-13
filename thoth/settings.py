"""The Harness's model settings, as plain text the person can read and edit.

    default = openai/gpt-5.5, high
    fallback = opencode-go/kimi-k2

The Default and Fallback models are settings, never code (CONTEXT.md).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from osiris.platform import FileSystem

from thoth.engine import ModelRef

#: Relative to the home.
MODELS_FILE = ".config/osiris/harness/models"


@dataclass(frozen=True)
class Models:
    default: ModelRef | None
    fallback: ModelRef | None


def read_models(text: str) -> Models:
    pairs = (line.partition("=") for line in text.splitlines())
    values = {key.strip(): value.strip() for key, _, value in pairs}
    return Models(
        default=_model(values.get("default")), fallback=_model(values.get("fallback"))
    )


def _model(text: str | None) -> ModelRef | None:
    named, _, variant = (text or "").partition(",")
    provider, _, model = named.strip().partition("/")
    if not (provider and model):
        return None
    return ModelRef(provider, model, variant.strip() or None)


def _named(ref: ModelRef) -> str:
    level = f", {ref.variant}" if ref.variant is not None else ""
    return f"{ref.provider}/{ref.model}{level}"


def write_models(models: Models) -> str:
    lines = [
        f"{key} = {_named(ref)}"
        for key, ref in (("default", models.default), ("fallback", models.fallback))
        if ref is not None
    ]
    return "\n".join(lines) + "\n"


def load_models(files: FileSystem, home: Path) -> Models:
    path = home / MODELS_FILE
    return read_models(files.read(path)) if files.exists(path) else Models(None, None)


def save_models(files: FileSystem, home: Path, models: Models) -> None:
    files.write(home / MODELS_FILE, write_models(models))

"""The effort level beside the model button: offered only for a model that
has levels, and named on the model button once chosen. What it lists is
decided in thoth/model_menu.py."""

from __future__ import annotations

from types import SimpleNamespace

from tests.gtk.conftest import now
from thoth.accounts import ModelInfo, Provider
from thoth.engine import ModelRef
from thoth.settings import Models

from .test_drawer import FakeApp

SOL = ModelInfo(
    ModelRef("openai", "gpt-6.2-sol"),
    "GPT-6.2 Sol",
    family="gpt-6.2",
    variants=("low", "medium", "high"),
)
PICKLE = ModelInfo(ModelRef("opencode", "big-pickle"), "Big Pickle")


def composer(in_use: ModelRef):
    """The composer of a new Conversation, ``in_use`` its default model."""
    from thoth.ui.drawer import Drawer

    app = FakeApp()
    app.background = now
    app.models = Models(in_use, None)
    app.accounts = SimpleNamespace(
        models=lambda: [SOL, PICKLE],
        providers=lambda: [Provider("openai", "OpenAI", (), True)],
    )
    window = Drawer(app)
    window.refresh()
    return window


def test_the_model_button_names_the_level_in_use() -> None:
    window = composer(SOL.ref.at("high"))

    assert window.composer.model_label.get_text() == "GPT-6.2 Sol, high"

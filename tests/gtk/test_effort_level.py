"""The effort level in the model menu: offered only for a model that has
levels, and named on the model button once chosen. What it lists is decided
in thoth/model_menu.py."""

from __future__ import annotations

from types import SimpleNamespace

from gi.repository import Gtk

from tests.gtk.conftest import now, widgets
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


def choose(window, name: str) -> None:
    """Open the model menu and press the level named ``name``."""
    window.composer.model_menu.set_active(True)
    (button,) = [
        b
        for b in widgets(window.composer.model_list.levels)
        if isinstance(b, Gtk.ToggleButton) and b.get_label() == name
    ]
    button.emit("clicked")


def test_choosing_a_level_chooses_the_model_at_that_level() -> None:
    """It reaches the Engine as the model's variant, from the next answer."""
    window = composer(SOL.ref)

    choose(window, "High")

    assert window.app.models.default == SOL.ref.at("high")
    assert window.composer.model_label.get_text() == "GPT-6.2 Sol, high"
    assert not window.composer.model_menu.get_active()


def test_default_leaves_the_level_to_the_model() -> None:
    window = composer(SOL.ref.at("low"))

    choose(window, "Default")

    assert window.app.models.default == SOL.ref

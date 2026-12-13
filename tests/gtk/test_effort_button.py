"""The effort level beside the model button: offered only for a model that
has levels, and named on the model button once chosen. What it lists is
decided in thoth/model_menu.py."""

from __future__ import annotations

from types import SimpleNamespace

from gi.repository import Gtk

from tests.gtk.conftest import now, texts, widgets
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


def test_a_model_with_levels_offers_them_beside_the_model_button() -> None:
    window = composer(SOL.ref)

    button = window.composer.effort_menu
    assert button.get_visible()
    # After it: Allow everything stays beside the model menu (#228).
    assert window.composer.model_menu.get_next_sibling() is button
    assert texts(button.get_popover()) == ["Default", "Low", "Medium", "High"]


def test_the_level_in_use_is_marked_in_the_menu() -> None:
    window = composer(SOL.ref.at("medium"))

    rows = [
        row
        for row in widgets(window.composer.effort_menu.get_popover())
        if isinstance(row, Gtk.Button)
    ]
    marked = [
        texts(row)
        for row in rows
        if any(isinstance(w, Gtk.Image) and w.get_opacity() > 0 for w in widgets(row))
    ]
    assert marked == [["Medium"]]


def test_a_model_with_no_levels_shows_no_level_control() -> None:
    window = composer(SOL.ref)

    window.app.models = Models(PICKLE.ref, None)
    window.refresh()

    assert not window.composer.effort_menu.get_visible()


def test_choosing_a_level_chooses_the_model_at_that_level() -> None:
    """It reaches the Engine as the model's variant, from the next answer."""
    from tests.gtk.conftest import find

    window = composer(SOL.ref)

    menu = window.composer.effort_menu.get_popover()
    find(menu, Gtk.Label, "High").get_ancestor(Gtk.Button).emit("clicked")

    assert window.app.models.default == SOL.ref.at("high")
    assert window.composer.model_label.get_text() == "GPT-6.2 Sol, high"


def test_default_leaves_the_level_to_the_model() -> None:
    from tests.gtk.conftest import find

    window = composer(SOL.ref.at("low"))

    menu = window.composer.effort_menu.get_popover()
    find(menu, Gtk.Label, "Default").get_ancestor(Gtk.Button).emit("clicked")

    assert window.app.models.default == SOL.ref


def test_the_level_cannot_be_chosen_while_the_service_is_out_of_reach() -> None:
    """As the model cannot: the choice would go nowhere."""
    window = composer(SOL.ref)

    window.app.service_reached = False
    window.refresh()

    assert not window.composer.effort_menu.get_sensitive()


def test_the_level_button_is_a_gauge_alone() -> None:
    """The model button already names the level, and the composer's row has
    little room in a narrow drawer: the level button takes an icon's."""
    window = composer(SOL.ref)

    face = window.composer.effort_menu.get_child()
    assert [w.get_icon_name() for w in widgets(face) if isinstance(w, Gtk.Image)] == [
        "power-profile-performance-symbolic"
    ]

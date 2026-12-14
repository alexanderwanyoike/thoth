"""The effort level in the model menu: offered only for a model that has
levels, and named on the model button once chosen. What it lists is decided
in thoth/model_menu.py."""

from __future__ import annotations

from types import SimpleNamespace

from gi.repository import Gdk, Gtk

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


def test_the_model_button_names_the_level_in_use_in_a_quieter_tone() -> None:
    window = composer(SOL.ref.at("high"))

    assert window.composer.model_label.get_text() == "GPT-6.2 Sol"
    level = window.composer.level_label
    assert level.get_visible()
    assert level.get_text() == "High"
    assert level.has_css_class("dim-label")


def test_the_model_button_shows_no_level_at_default() -> None:
    window = composer(SOL.ref)

    assert not window.composer.level_label.get_visible()


def opened(window):
    """What the model button opens: the effort panel or the model list."""
    window.composer.model_menu.set_active(True)
    return window.composer.model_menu.get_popover().get_child()


def test_a_model_with_levels_opens_the_effort_panel() -> None:
    window = composer(SOL.ref.at("high"))

    assert opened(window) is window.composer.effort_panel


def test_the_effort_popup_shows_the_current_models_mark_on_each_open() -> None:
    window = composer(SOL.ref.at("high"))
    claude = ModelInfo(ModelRef("claude-agent", "opus"), "Opus", variants=("high",))
    unknown = ModelInfo(PICKLE.ref, PICKLE.name, variants=("low",))
    window.app.accounts.models = lambda: [SOL, claude, unknown]

    def switch(model: ModelInfo) -> None:
        window.composer.effort_panel.other_model.emit("clicked")
        menu = window.composer.model_list
        menu.search.set_text(model.name)
        menu.key(None, Gdk.KEY_Return, 0, 0)
        assert not window.composer.model_menu.get_active()

    def marks() -> list[str | None]:
        panel = opened(window)
        return [
            icon.get_icon_name()
            for icon in widgets(panel.other_model)
            if isinstance(icon, Gtk.Image) and icon.has_css_class("harness-logo")
        ]

    assert marks() == ["osiris-provider-openai-symbolic"]
    switch(claude)
    assert marks() == ["osiris-maker-anthropic-symbolic"]
    switch(unknown)
    assert not marks()
    assert any(
        isinstance(w, Gtk.Label) and w.get_text() == "B"
        for w in widgets(window.composer.effort_panel.other_model)
    )
    window.destroy()


def test_a_model_with_no_levels_opens_the_model_list() -> None:
    window = composer(PICKLE.ref)

    assert opened(window) is window.composer.model_list


def test_the_panel_shows_the_level_over_the_model_and_a_stop_per_level() -> None:
    """Default first, then Low, Medium and High, with High chosen."""
    panel = opened(composer(SOL.ref.at("high")))

    assert panel.level.get_text() == "High"
    assert panel.model.get_text() == "GPT-6.2 Sol"
    stops = panel.slider.get_adjustment()
    assert (stops.get_lower(), stops.get_upper()) == (0, 3)
    assert panel.slider.get_value() == 3


def choices(window) -> list[ModelRef]:
    """Each model the composer chooses from now on."""
    chosen: list[ModelRef] = []
    window.app.choose_model = chosen.append
    return chosen


def test_dragging_the_slider_names_the_nearest_level_and_letting_go_chooses_it() -> (
    None
):
    """The knob moves freely under the pointer and rests on the stop it is
    let go nearest, which is then chosen, the panel still open. A press and
    a release cannot be made under Xvfb from Python, so the test calls what
    the panel's event controller calls on each."""
    window = composer(SOL.ref)
    panel = opened(window)
    chosen = choices(window)

    panel.hold()
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 1.8)
    assert panel.level.get_text() == "Medium"
    assert chosen == []

    panel.let_go()
    assert panel.slider.get_value() == 2
    assert chosen == [SOL.ref.at("medium")]
    assert window.composer.model_menu.get_active()


def test_a_drag_held_on_a_stop_chooses_nothing_until_let_go() -> None:
    """Review of PR 197: GTK clamps a drag past the end to a whole value,
    which chose the end stop while the knob was still held."""
    window = composer(SOL.ref)
    panel = opened(window)
    chosen = choices(window)

    panel.hold()
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 3.0)
    assert chosen == []

    panel.let_go()
    panel.let_go()
    assert chosen == [SOL.ref.at("high")]


def test_letting_go_on_the_stop_in_use_chooses_nothing() -> None:
    window = composer(SOL.ref.at("low"))
    panel = opened(window)
    chosen = choices(window)

    panel.hold()
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 1.2)
    panel.let_go()

    assert chosen == []


def test_a_drag_left_held_does_not_hold_the_panel_shown_again() -> None:
    """Review of PR 197: a drag that ends with no release, as when Escape
    closes the panel, left keys choosing nothing once it opened again."""
    window = composer(SOL.ref)
    panel = opened(window)
    chosen = choices(window)
    panel.hold()
    window.composer.model_menu.set_active(False)

    opened(window)
    panel.slider.emit("move-slider", Gtk.ScrollType.STEP_FORWARD)

    assert chosen == [SOL.ref.at("low")]


def pointer(panel, kind, finger: str = "first") -> None:
    """PyGObject can pass None as the signal argument during a real drag."""
    event = SimpleNamespace(
        get_event_type=lambda: kind, get_event_sequence=lambda: finger
    )
    panel.on_pointer(SimpleNamespace(get_current_event=lambda: event), None)


def test_dragging_with_a_mouse_previews_until_the_button_is_released() -> None:
    window = composer(SOL.ref.at("high"))
    panel = opened(window)
    chosen = choices(window)

    pointer(panel, Gdk.EventType.BUTTON_PRESS)
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 2.0)
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 1.1)
    assert panel.level.get_text() == "Low"
    assert chosen == []

    pointer(panel, Gdk.EventType.BUTTON_RELEASE)
    assert chosen == [SOL.ref.at("low")]
    window.destroy()


def test_a_touch_drag_chooses_once_when_the_finger_lifts() -> None:
    """Review of PR 197: a touch sends no button press, so a touch drag
    chose at each stop it crossed. GTK events cannot be made from Python,
    so the test hands the panel's event controller stand-ins for them."""
    window = composer(SOL.ref)
    panel = opened(window)
    chosen = choices(window)

    pointer(panel, Gdk.EventType.TOUCH_BEGIN)
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 1.0)
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 2.0)
    assert chosen == []

    pointer(panel, Gdk.EventType.TOUCH_END)
    assert chosen == [SOL.ref.at("medium")]


def test_a_cancelled_touch_chooses_nothing_and_the_knob_goes_back() -> None:
    """Review of PR 197: the system took the touch, so the person did not
    let go on a level."""
    window = composer(SOL.ref.at("low"))
    panel = opened(window)
    chosen = choices(window)

    pointer(panel, Gdk.EventType.TOUCH_BEGIN)
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 3.0)
    pointer(panel, Gdk.EventType.TOUCH_CANCEL)

    assert chosen == []
    assert panel.slider.get_value() == 1
    assert panel.level.get_text() == "Low"


def test_a_second_finger_does_not_end_the_first_fingers_drag() -> None:
    """Review of PR 197: only the touch that took hold of the knob lets go
    of it."""
    window = composer(SOL.ref)
    panel = opened(window)
    chosen = choices(window)

    pointer(panel, Gdk.EventType.TOUCH_BEGIN, "first")
    pointer(panel, Gdk.EventType.TOUCH_BEGIN, "second")
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 1.0)
    pointer(panel, Gdk.EventType.TOUCH_END, "second")
    panel.slider.emit("change-value", Gtk.ScrollType.JUMP, 2.0)
    assert chosen == []

    pointer(panel, Gdk.EventType.TOUCH_END, "first")
    assert chosen == [SOL.ref.at("medium")]


def test_a_key_moves_the_slider_a_stop_and_chooses_it() -> None:
    window = composer(SOL.ref.at("low"))
    panel = opened(window)

    chosen = choices(window)

    panel.slider.emit("move-slider", Gtk.ScrollType.STEP_FORWARD)

    assert panel.level.get_text() == "Medium"
    assert chosen == [SOL.ref.at("medium")]


def test_reset_sets_the_level_back_to_default() -> None:
    window = composer(SOL.ref.at("high"))
    panel = opened(window)

    panel.reset.emit("clicked")

    assert window.app.models.default == SOL.ref
    assert panel.slider.get_value() == 0
    assert panel.level.get_text() == "Default"


def test_reset_clears_a_level_the_model_no_longer_offers() -> None:
    """Review of PR 197: the stale level sits at Default's stop already, so
    moving the slider there changed nothing and the level stayed kept."""
    window = composer(SOL.ref.at("max"))
    panel = opened(window)

    panel.reset.emit("clicked")

    assert window.app.models.default == SOL.ref


def test_reset_at_default_chooses_nothing() -> None:
    window = composer(SOL.ref)
    panel = opened(window)
    chosen = choices(window)

    panel.reset.emit("clicked")

    assert chosen == []


def test_the_level_and_model_block_opens_the_model_list() -> None:
    """To switch model from the panel; the list reads the models afresh."""
    window = composer(SOL.ref.at("high"))
    panel = opened(window)

    panel.other_model.emit("clicked")

    assert window.composer.model_menu.get_popover().get_child() is (
        window.composer.model_list
    )
    names = [row.model.name for row in window.composer.model_list.list]
    assert names == ["GPT-6.2 Sol", "Big Pickle"]


def test_the_slider_marks_each_stop() -> None:
    panel = opened(composer(SOL.ref.at("high")))

    marks = [w for w in widgets(panel.slider) if w.get_css_name() == "mark"]
    assert len(marks) == 4


def test_the_dots_on_the_filled_track_show_over_it_and_the_knob_hides_its_own() -> None:
    """GTK draws marks under the track, where the accent fill hid them; the
    dot under the knob would show through it."""
    panel = opened(composer(SOL.ref.at("medium")))

    (marks,) = [w for w in widgets(panel.slider) if w.get_css_name() == "marks"]
    (trough,) = [w for w in widgets(panel.slider) if w.get_css_name() == "trough"]
    assert marks.get_prev_sibling() is trough
    dots = [w for w in widgets(marks) if w.get_css_name() == "mark"]
    assert [d.has_css_class("filled") for d in dots] == [True, True, False, False]
    assert [d.has_css_class("under-knob") for d in dots] == [False, False, True, False]

"""The Harness's own look stays on top of the GTK 4 user sheet, which a Skin
fills with whole-window rules; below it, a Skin's solid window background
replaces the drawer's glass."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from gi.repository import Adw, Gdk, Gsk, Gtk
from osiris.apps.user_css import UserCss

from thoth.ui.look import Look

from .conftest import a_program, look_parts, settle, widgets


def test_the_drawers_look_outranks_the_user_sheet(tmp_path: Path) -> None:
    """A Skin's sheet redefining libadwaita's window colour leaves the
    drawer in the Theme's."""
    sheet = tmp_path / "gtk.css"
    sheet.write_text(
        "@define-color window_bg_color #ff0000;"
        " label.look-probe { color: @window_bg_color; }"
    )
    UserCss(sheet)
    Look(tmp_path, lambda: None, look_parts())
    probe = Gtk.Label(css_classes=["look-probe"])
    assert probe.get_color().to_string() != "rgb(255,0,0)"


@pytest.fixture
def frozen_sheet() -> Iterator[Callable[[str], None]]:
    """What GTK read from the user sheet at startup: it never reloads that,
    so a Skin worn then keeps its literal colours after the Skin changes."""
    frozen = Gtk.CssProvider()
    display = Gdk.Display.get_default()
    assert display is not None
    Gtk.StyleContext.add_provider_for_display(
        display, frozen, Gtk.STYLE_PROVIDER_PRIORITY_USER
    )
    yield frozen.load_from_string
    Gtk.StyleContext.remove_provider_for_display(display, frozen)


def test_typed_text_is_in_the_themes_colour_whatever_gtk_read_at_startup(
    tmp_path: Path, frozen_sheet: Callable[[str], None]
) -> None:
    """Filming a demo: the drawer had started under a Skin whose sheet wrote
    the old Theme's dark text, and the prompt vanished on a dark Theme."""
    frozen_sheet("textview, textview > text, text { color: #ff0000; }")
    for skin in ("studio", "bubbles", "transcript"):
        (tmp_path / ".config/osiris/harness").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".config/osiris/harness/skin").write_text(skin)
        look = Look(tmp_path, lambda: None, look_parts())
        foreground = Gdk.RGBA()
        foreground.parse(look.theme["colors"]["foreground"])
        prompt = Gtk.TextView()
        prompt.get_buffer().set_text("Make me a Theme")
        window = Gtk.Window(child=prompt)
        window.present()
        settle(lambda shown=prompt: shown.get_width() > 0)
        colours = painted(prompt)
        window.destroy()
        assert foreground.to_string() in colours, (skin, colours)
        assert "rgb(255,0,0)" not in colours, (skin, colours)
        assert Gtk.Text().get_color().equal(foreground), skin


def painted(widget: Gtk.Widget) -> set[str]:
    """The flat and text colours a widget paints, read from its render nodes."""
    snapshot = Gtk.Snapshot()
    Gtk.WidgetPaintable.new(widget).snapshot(
        snapshot, widget.get_width(), widget.get_height()
    )
    found: set[str] = set()

    def walk(node: Gsk.RenderNode | None) -> None:
        if isinstance(node, (Gsk.ColorNode, Gsk.TextNode)):
            found.add(node.get_color().to_string())
        elif isinstance(node, Gsk.ContainerNode):
            for index in range(node.get_n_children()):
                walk(node.get_child(index))
        elif node is not None and hasattr(node, "get_child"):
            walk(node.get_child())

    walk(snapshot.to_node())
    return found


def test_a_switch_that_is_on_fills_with_the_themes_accent_whatever_gtk_read_at_startup(
    tmp_path: Path, frozen_sheet: Callable[[str], None]
) -> None:
    """Filming a demo: Allow everything stayed in the old Theme's accent."""
    frozen_sheet("switch:checked { background-color: #ff0000; }")
    for skin in ("studio", "bubbles", "transcript"):
        (tmp_path / ".config/osiris/harness").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".config/osiris/harness/skin").write_text(skin)
        look = Look(tmp_path, lambda: None, look_parts())
        accent = Gdk.RGBA()
        accent.parse(look.theme["colors"]["accent"])
        switch = Gtk.Switch(active=True)
        window = Gtk.Window(child=switch)
        window.present()
        settle(lambda shown=switch: shown.get_width() > 0)
        colours = painted(switch)
        window.destroy()
        assert accent.to_string() in colours, (skin, colours)
        assert "rgb(255,0,0)" not in colours, (skin, colours)


def test_the_drawer_turns_light_when_the_theme_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Filming a demo: after a dark Theme gave way to a light one, the
    message box kept the dark Theme's near-white text on the light drawer."""
    import engine

    record = tmp_path / "theme"
    record.write_text("rose-pine\n")
    monkeypatch.setattr(engine, "STATE", str(record))
    manager = Adw.StyleManager.get_default()
    manager.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
    look = Look(tmp_path, lambda: None, look_parts())
    record.write_text("rose-pine-dawn\n")
    assert settle(lambda: manager.get_color_scheme() == Adw.ColorScheme.FORCE_LIGHT)
    assert look is not None


def test_code_is_drawn_in_the_themes_terminal_font(tmp_path: Path) -> None:
    look = Look(tmp_path, lambda: None, look_parts())
    loaded = look._provider.to_string()
    assert "calt" in loaded and "liga" in loaded


def test_the_look_keeps_the_theme_it_loaded(tmp_path: Path) -> None:
    """For what draws itself from the Theme, such as a terminal."""
    look = Look(tmp_path, lambda: None, look_parts())
    assert "background" in look.theme["colors"]


def test_a_panels_tabs_are_slim_in_every_look(tmp_path: Path) -> None:
    """The person found 26px tabs too big; 20px is the most a tab stands."""
    import time

    from gi.repository import GLib

    from thoth.ui.canvas import Canvas

    from .conftest import widgets

    for look in ("studio", "bubbles", "transcript"):
        (tmp_path / ".config/osiris/harness").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".config/osiris/harness/skin").write_text(look)
        Look(tmp_path, lambda: None, look_parts())
        canvas = Canvas(read=lambda _p: "print(1)\n", open_in_code=lambda _f, _p: None)
        canvas.show_programs(
            [(a_program("timer", "Timer", tmp_path), [Path("main.py")])]
        )
        window = Gtk.Window(child=canvas, default_width=1200, default_height=700)
        window.present()
        context = GLib.MainContext.default()
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            context.iteration(False)
        tab = next(
            w for w in widgets(canvas) if "harness-group-tab" in w.get_css_classes()
        )
        height = tab.get_height()
        window.destroy()
        assert 0 < height <= 20, (look, height)


def test_the_pickers_chosen_entry_keeps_its_name_in_the_text_colour_in_every_look(
    tmp_path: Path,
) -> None:
    """The chosen row is marked by a soft fill, as the person's reference
    shows, not by recolouring its name."""
    from gi.repository import Gdk

    from thoth.picker import Entry
    from thoth.ui.composer_picker import Picker

    readme = Entry("file", "/home/tester/Code/timer/README.md", "README.md", "")
    for skin in ("studio", "bubbles", "transcript"):
        (tmp_path / ".config/osiris/harness").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".config/osiris/harness/skin").write_text(skin)
        look = Look(tmp_path, lambda: None, look_parts())
        entry = Gtk.TextView()
        window = Gtk.Window(child=entry)
        window.present()
        picker = Picker(entry, lambda _sign: [readme])
        entry.get_buffer().set_text("@")
        row = picker.list.get_selected_row()
        label = next(
            w for w in widgets(row) if "harness-picker-label" in w.get_css_classes()
        )
        text = Gdk.RGBA()
        text.parse(look.theme["colors"]["foreground"])
        window.destroy()
        assert label.get_color().equal(text), skin


def test_a_working_connector_says_so_in_the_themes_success_colour_in_every_look(
    tmp_path: Path,
) -> None:
    from gi.repository import Gdk

    from thoth.connectors import Connector, State
    from thoth.ui.connectors_page import ConnectorsPage

    from .conftest import now

    wiki = Connector("wiki", url="https://w.example/mcp")
    for skin in ("studio", "bubbles", "transcript"):
        (tmp_path / ".config/osiris/harness").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".config/osiris/harness/skin").write_text(skin)
        look = Look(tmp_path, lambda: None, look_parts())
        page = ConnectorsPage(
            SimpleNamespace(
                read=lambda: [wiki], save=lambda _c: True, remove=lambda _n: True
            ),
            states=lambda: {"wiki": State("connected")},
            background=now,
        )
        window = Gtk.Window(child=page)
        window.present()
        said = next(
            w for w in widgets(page) if "harness-connector-state" in w.get_css_classes()
        )
        success = Gdk.RGBA()
        success.parse(look.theme["colors"]["success"])
        window.destroy()
        assert said.get_color().equal(success), skin


def test_a_question_waiting_on_the_person_ticks_in_the_themes_warning_in_every_look(
    tmp_path: Path,
) -> None:
    from gi.repository import Gdk

    from thoth.rail import Tick
    from thoth.ui.rail import Rail

    for skin in ("studio", "bubbles", "transcript"):
        (tmp_path / ".config/osiris/harness").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".config/osiris/harness/skin").write_text(skin)
        look = Look(tmp_path, lambda: None, look_parts())
        shown = Rail(on_jump=lambda _i: None)
        shown.show_ticks([Tick(0.5, True, "waiting", "list /etc")])
        window = Gtk.Window(child=shown)
        window.present()
        line = next(
            w for w in widgets(shown) if "harness-rail-line" in w.get_css_classes()
        )
        warning = Gdk.RGBA()
        warning.parse(look.theme["colors"]["warning"])
        window.destroy()
        assert line.get_color().equal(warning), skin


def test_a_question_that_changed_something_ticks_in_the_themes_accent(
    tmp_path: Path,
) -> None:
    """Tints follow the Theme's own accent rather than a fixed green."""
    from gi.repository import Gdk

    from thoth.rail import Tick
    from thoth.ui.rail import Rail

    for skin in ("studio", "bubbles", "transcript"):
        (tmp_path / ".config/osiris/harness").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".config/osiris/harness/skin").write_text(skin)
        look = Look(tmp_path, lambda: None, look_parts())
        shown = Rail(on_jump=lambda _i: None)
        shown.show_ticks([Tick(0.5, True, "changed", "make it calm", current=True)])
        window = Gtk.Window(child=shown)
        window.present()
        line = next(
            w for w in widgets(shown) if "harness-rail-line" in w.get_css_classes()
        )
        accent = Gdk.RGBA()
        accent.parse(look.theme["colors"]["accent"])
        window.destroy()
        assert line.get_color().equal(accent), skin


def test_no_look_flashes_a_glow_at_the_end_of_a_scroll(tmp_path: Path) -> None:
    """The person found the glow at the top and bottom of a scroll annoying."""
    import re

    for look in ("studio", "bubbles", "transcript"):
        (tmp_path / ".config/osiris/harness").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".config/osiris/harness/skin").write_text(look)
        loaded = Look(tmp_path, lambda: None, look_parts())._provider.to_string()
        rules = re.findall(r"([^{}]*overshoot[^{}]*)\{([^}]*)\}", loaded)
        assert rules, look
        assert all("background-image: none" in body for _, body in rules), look


def test_the_effort_slider_centres_its_stops_on_a_tall_track(
    tmp_path: Path,
) -> None:
    from thoth.engine import ModelRef
    from thoth.model_menu import EffortChoice, EffortView
    from thoth.ui.effort_panel import EffortPanel

    sol = ModelRef("openai", "gpt-6.2-sol")
    stops = tuple(
        EffortChoice(name, sol.at(level))
        for name, level in (("Default", None), ("Low", "low"), ("High", "high"))
    )
    for skin in ("studio", "bubbles", "transcript"):
        (tmp_path / ".config/osiris/harness").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".config/osiris/harness/skin").write_text(skin)
        Look(tmp_path, lambda: None, look_parts())
        panel = EffortPanel(on_chosen=lambda _m: None, on_models=lambda: None)
        panel.show_view(EffortView("GPT-6.2 Sol", stops, 1, sol.at("low"), "openai"))
        window = Gtk.Window(child=panel)
        window.present()
        settle(lambda shown=panel: shown.get_width() > 0)
        (trough,) = [w for w in widgets(panel.slider) if w.get_css_name() == "trough"]
        dots = [w for w in widgets(panel.slider) if w.get_css_name() == "indicator"]
        track = trough.compute_bounds(panel.slider)[1]
        sizes = [(dot.get_width(), dot.get_height()) for dot in dots]
        middles = [
            (at := dot.compute_bounds(panel.slider)[1]).get_y() + at.get_height() / 2
            for dot in dots
        ]
        window.destroy()
        assert len(dots) == 3, skin
        assert all(wide == high >= 3 for wide, high in sizes), (skin, sizes)
        assert track.get_height() >= 14, skin
        centre = track.get_y() + track.get_height() / 2
        assert all(abs(middle - centre) <= 1 for middle in middles), (skin, middles)


def test_switching_from_effort_to_models_keeps_the_popup_width(tmp_path: Path) -> None:
    from .test_effort_level import SOL, composer, opened

    Look(tmp_path, lambda: None, look_parts())
    window = composer(SOL.ref.at("medium"))
    panel = opened(window)
    panel.model.set_text(
        "Claude Opus with extended thinking and long context (Preview)"
    )
    width = panel.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
    panel.other_model.emit("clicked")
    menu = window.composer.model_list
    assert width == menu.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
    assert width < 400
    window.destroy()


def test_model_rows_offer_a_tall_target(tmp_path: Path) -> None:
    from .test_model_menu import menu

    Look(tmp_path, lambda: None, look_parts())
    picker, _ = menu()
    for row in picker.list:
        assert row.measure(Gtk.Orientation.VERTICAL, -1)[0] >= 40

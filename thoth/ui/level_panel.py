"""The effort panel the model button opens for a model with effort levels:
the level over the model's name, and a slider with a stop per level. What
it shows is decided in thoth/model_menu.py; this draws it."""

from gi.repository import Gtk

from thoth.model_menu import EffortPanel


class LevelPanel(Gtk.Box):
    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add_css_class("harness-effort")
        self.level = Gtk.Label(xalign=0)
        self.level.add_css_class("harness-effort-level")
        self.model = Gtk.Label(xalign=0)
        self.model.add_css_class("harness-meta")
        self.model.add_css_class("dim-label")
        names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        names.append(self.level)
        names.append(self.model)
        top = Gtk.Box(spacing=10)
        top.append(Gtk.Image(icon_name="power-profile-performance-symbolic"))
        top.append(names)
        self.append(top)
        self.slider = Gtk.Scale(draw_value=False, hexpand=True)
        self.slider.add_css_class("harness-effort-slider")
        self.append(self.slider)

    def show_panel(self, panel: EffortPanel) -> None:
        self.level.set_text(panel.level)
        self.model.set_text(panel.model)
        self.slider.set_range(0, len(panel.stops) - 1)
        self.slider.set_value(panel.chosen)

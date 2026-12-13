"""The effort level button beside the model button. Which levels it lists is
decided in thoth/model_menu.py; this draws them."""

from collections.abc import Callable

from gi.repository import Gtk

from thoth.engine import ModelRef
from thoth.model_menu import EffortChoice


class EffortMenu(Gtk.MenuButton):
    def __init__(self, *, on_chosen: Callable[[ModelRef], object]) -> None:
        self._on_chosen = on_chosen
        self._shown: tuple[EffortChoice, ...] | None = None
        self._menu = Gtk.Popover()
        face = Gtk.Box(spacing=4)
        face.append(Gtk.Image(icon_name="pan-down-symbolic"))
        face.append(Gtk.Image(icon_name="power-profile-balanced-symbolic"))
        super().__init__(
            child=face,
            tooltip_text="Effort level",
            visible=False,
            popover=self._menu,
        )
        self.add_css_class("flat")

    def show_levels(self, levels: tuple[EffortChoice, ...]) -> None:
        """No levels hides the button."""
        if levels == self._shown:
            return
        self._shown = levels
        self.set_visible(bool(levels))
        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for level in levels:
            rows.append(self._row(level))
        self._menu.set_child(rows)

    def _row(self, level: EffortChoice) -> Gtk.Button:
        row = Gtk.Button(child=_line(level))
        row.add_css_class("flat")

        def clicked(_button: Gtk.Button) -> None:
            self.popdown()
            self._on_chosen(level.model)

        row.connect("clicked", clicked)
        return row


def _line(level: EffortChoice) -> Gtk.Box:
    line = Gtk.Box(spacing=8)
    line.append(Gtk.Label(label=level.name, xalign=0, hexpand=True))
    # Every row has the mark, seen only on the chosen one, so names line up.
    line.append(
        Gtk.Image(icon_name="object-select-symbolic", opacity=int(level.chosen))
    )
    return line

"""The effort level button beside the model button. Which levels it lists is
decided in thoth/model_menu.py; this draws them."""

from gi.repository import Gtk

from thoth.model_menu import EffortChoice


class EffortMenu(Gtk.MenuButton):
    def __init__(self) -> None:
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
            row = Gtk.Button(label=level.name)
            row.add_css_class("flat")
            if isinstance(name := row.get_child(), Gtk.Label):
                name.set_xalign(0)
            rows.append(row)
        self._menu.set_child(rows)

"""The Project button in a new Conversation's composer. What it reads and
lists is decided in thoth/ui/project_presenter.py; this draws it."""

from collections.abc import Callable
from functools import partial
from pathlib import Path

from gi.repository import Gtk, Pango

from thoth.ui.project_presenter import ProjectButton

NEW_PROJECT = "New project…"


class ProjectMenu(Gtk.MenuButton):
    def __init__(
        self,
        *,
        on_chosen: Callable[[Path | None], object],
        on_new: Callable[[], object],
    ) -> None:
        self._on_chosen = on_chosen
        self._on_new = on_new
        self._shown: ProjectButton | None = None
        self._face = Gtk.Label(ellipsize=Pango.EllipsizeMode.END)
        self._face.add_css_class("harness-meta")
        self._menu = Gtk.Popover()
        face = Gtk.Box(spacing=4)
        face.append(Gtk.Image(icon_name="pan-down-symbolic"))
        face.append(Gtk.Image(icon_name="folder-symbolic"))
        face.append(self._face)
        super().__init__(
            child=face,
            tooltip_text="Project",
            visible=False,
            popover=self._menu,
        )
        self.add_css_class("flat")

    def show_button(self, button: ProjectButton) -> None:
        if button == self._shown:
            return
        self._shown = button
        self._face.set_text(button.face)
        self.set_visible(button.shown)
        choices = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for choice in button.choices:
            choices.append(
                self._row(choice.name, partial(self._on_chosen, choice.folder))
            )
        choices.append(Gtk.Separator())
        choices.append(self._row(NEW_PROJECT, self._on_new))
        self._menu.set_child(choices)

    def _row(self, label: str, act: Callable[[], object]) -> Gtk.Button:
        row = Gtk.Button(label=label)
        row.add_css_class("flat")
        if isinstance(name := row.get_child(), Gtk.Label):
            name.set_xalign(0)

        def clicked(_button: Gtk.Button) -> None:
            self.popdown()
            act()

        row.connect("clicked", clicked)
        return row

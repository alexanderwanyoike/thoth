"""The Project button in a new Conversation's composer. What it reads and
lists is decided in thoth/ui/project_presenter.py; this draws it."""

from collections.abc import Callable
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
        super().__init__(
            child=self._face,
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
            choices.append(self._choice(choice.name, choice.folder))
        new = Gtk.Button(label=NEW_PROJECT)
        new.add_css_class("flat")
        new.connect("clicked", lambda _b: self._new())
        choices.append(new)
        self._menu.set_child(choices)

    def _choice(self, name: str, folder: Path | None) -> Gtk.Button:
        choice = Gtk.Button(label=name)
        choice.add_css_class("flat")
        choice.connect("clicked", lambda _b: self._chosen(folder))
        return choice

    def _new(self) -> None:
        self.popdown()
        self._on_new()

    def _chosen(self, folder: Path | None) -> None:
        self.popdown()
        self._on_chosen(folder)

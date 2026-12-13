"""The Project button in a new Conversation's composer. What it reads and
lists is decided in thoth/ui/project_presenter.py; this draws it."""

from gi.repository import Gtk, Pango

from thoth.ui.project_presenter import ProjectButton

NEW_PROJECT = "New project…"


class ProjectMenu(Gtk.MenuButton):
    def __init__(self) -> None:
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
        self._face.set_text(button.face)
        self.set_visible(button.shown)
        choices = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for label in (*(choice.name for choice in button.choices), NEW_PROJECT):
            choice = Gtk.Button(label=label)
            choice.add_css_class("flat")
            choices.append(choice)
        self._menu.set_child(choices)

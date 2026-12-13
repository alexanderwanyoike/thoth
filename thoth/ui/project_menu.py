"""The Project button in a new Conversation's composer. What it reads and
lists is decided in thoth/ui/project_presenter.py; this draws it."""

from gi.repository import Gtk, Pango

from thoth.ui.project_presenter import ProjectButton


class ProjectMenu(Gtk.MenuButton):
    def __init__(self) -> None:
        self._face = Gtk.Label(ellipsize=Pango.EllipsizeMode.END)
        self._face.add_css_class("harness-meta")
        super().__init__(child=self._face, tooltip_text="Project", visible=False)
        self.add_css_class("flat")

    def show_button(self, button: ProjectButton) -> None:
        self._face.set_text(button.face)
        self.set_visible(button.shown)

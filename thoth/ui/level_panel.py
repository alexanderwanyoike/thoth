"""The effort panel the model button opens for a model with effort levels.
What it shows is decided in thoth/model_menu.py; this draws it."""

from gi.repository import Gtk


class LevelPanel(Gtk.Box):
    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)

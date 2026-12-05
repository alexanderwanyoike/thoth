"""A model's row in the model menu."""

from gi.repository import Gtk

from thoth.accounts import ModelInfo


class ModelRow(Gtk.ListBoxRow):
    def __init__(self, model: ModelInfo, child: Gtk.Widget) -> None:
        super().__init__(child=child)
        self.model = model

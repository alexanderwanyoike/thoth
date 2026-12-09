from gi.repository import Gtk


class ProblemLabel(Gtk.Label):
    def __init__(self) -> None:
        super().__init__(xalign=0, wrap=True, visible=False)
        self.add_css_class("harness-meta")

    def show_message(self, message: str | None) -> None:
        self.set_text(message or "")
        self.set_visible(bool(message))

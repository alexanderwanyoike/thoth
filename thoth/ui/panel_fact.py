"""A line of the Conversation panel: an icon and what it says."""

from gi.repository import Gtk, Pango


class PanelFact(Gtk.Box):
    def __init__(self, icon: str, text: str = "") -> None:
        super().__init__(spacing=8)
        self.add_css_class("harness-panel-fact")
        self.append(Gtk.Image(icon_name=icon))
        # Cut to the card's width rather than widening it.
        self.words = Gtk.Label(
            label=text,
            xalign=0,
            hexpand=True,
            max_width_chars=1,
            ellipsize=Pango.EllipsizeMode.END,
            tooltip_text=text,
        )
        self.append(self.words)

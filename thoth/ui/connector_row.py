"""A connector's row on the Connectors page."""

from gi.repository import Adw, Gtk, Pango

from thoth.connectors import Connector
from thoth.ui.connectors_presenter import reach_of


class ConnectorRow(Adw.ActionRow):
    """What the server reaches, then its state or Sign in, its switch and
    Remove; the page connects what each does."""

    def __init__(self, connector: Connector) -> None:
        super().__init__(
            title=connector.name,
            use_markup=False,
            subtitle=reach_of(connector),
            activatable=True,
            subtitle_lines=1,
            tooltip_text=reach_of(connector),
        )
        self.said = Gtk.Label(
            valign=Gtk.Align.CENTER,
            max_width_chars=22,
            ellipsize=Pango.EllipsizeMode.END,
        )
        self.said.add_css_class("harness-connector-state")
        self.add_suffix(self.said)
        self.sign_in = Gtk.Button(
            label="Sign in", valign=Gtk.Align.CENTER, visible=False
        )
        self.sign_in.add_css_class("harness-sign-in")
        self.add_suffix(self.sign_in)
        self.switch = Gtk.Switch(
            active=connector.on, valign=Gtk.Align.CENTER, tooltip_text="Use this server"
        )
        self.add_suffix(self.switch)
        self.trash = Gtk.Button(
            icon_name="user-trash-symbolic",
            valign=Gtk.Align.CENTER,
            tooltip_text="Remove this server",
        )
        self.trash.add_css_class("flat")
        self.add_suffix(self.trash)

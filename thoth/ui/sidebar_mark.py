"""Maker and status symbols in the sidebar."""

from gi.repository import Gtk

from thoth.status import Status
from thoth.ui.history_presenter import ConversationRow
from thoth.ui.maker_icon import maker_icon


def status_icon(status: Status, size: int = 16) -> Gtk.Widget:
    icon: Gtk.Widget
    if status is Status.WORKING:
        icon = Gtk.Spinner(spinning=True)
    else:
        icon = Gtk.Image(
            icon_name=f"osiris-{status.name.lower()}-symbolic", pixel_size=size
        )
    icon.set_size_request(size, size)
    icon.set_valign(Gtk.Align.CENTER)
    icon.add_css_class("harness-status")
    icon.add_css_class(status.name.lower())
    return icon


def conversation_mark(row: ConversationRow) -> Gtk.Widget:
    if row.status is not None:
        return status_icon(row.status)
    return Gtk.Image(icon_name=maker_icon(row.maker), pixel_size=16, width_request=16)

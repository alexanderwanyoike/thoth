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
    maker = maker_icon(row.maker)
    if maker is None and row.status is not None:
        return status_icon(row.status)
    image = Gtk.Image(icon_name=maker, pixel_size=16, width_request=16)
    if row.status is None:
        return image
    mark = Gtk.Overlay(child=image, valign=Gtk.Align.CENTER)
    badge = status_icon(row.status, 12)
    badge.set_halign(Gtk.Align.END)
    badge.set_valign(Gtk.Align.END)
    badge.add_css_class("badge")
    mark.add_overlay(badge)
    return mark

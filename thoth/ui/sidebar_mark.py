"""Maker and status symbols in the sidebar."""

from gi.repository import Adw, Gtk

from thoth.status import Status
from thoth.ui.maker_icon import maker_icon


def status_icon(status: Status, size: int = 16) -> Gtk.Widget:
    icon = Gtk.Image(pixel_size=size)
    if status is Status.WORKING:
        icon.set_from_paintable(Adw.SpinnerPaintable.new(icon))
    else:
        icon.set_from_icon_name(f"osiris-{status.name.lower()}-symbolic")
    icon.set_size_request(size, size)
    icon.set_valign(Gtk.Align.CENTER)
    icon.add_css_class("harness-status")
    icon.add_css_class(status.name.lower())
    return icon


def conversation_mark(maker: str | None, status: Status | None) -> Gtk.Widget:
    icon = maker_icon(maker)
    if icon is None and status is not None:
        return status_icon(status)
    image = Gtk.Image(icon_name=icon, pixel_size=16, width_request=16)
    if status is None:
        return image
    mark = Gtk.Overlay(child=image, valign=Gtk.Align.CENTER)
    badge = status_icon(status, 12)
    badge.set_halign(Gtk.Align.END)
    badge.set_valign(Gtk.Align.END)
    badge.add_css_class("badge")
    mark.add_overlay(badge)
    return mark

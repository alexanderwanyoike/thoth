"""A flat icon button, as the Canvas and its pages use in their bars."""

from collections.abc import Callable

from gi.repository import Gtk


def flat_button(icon: str, tip: str, act: Callable[[], object]) -> Gtk.Button:
    button = Gtk.Button(icon_name=icon, tooltip_text=tip)
    button.add_css_class("flat")
    button.connect("clicked", lambda _b: act())
    return button

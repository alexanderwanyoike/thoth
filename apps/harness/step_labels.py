"""The labels that show what a step asked for, exactly, on a turn's step and
on the approval card, so both show it the same way."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Pango  # noqa: E402 - GTK's version is set first

from thoth.detail import Detail  # noqa: E402 - GTK's version is set first


def exact_label(text: str) -> Gtk.Label:
    """Text shown as it is: wrapped anywhere, and selectable to copy."""
    return Gtk.Label(
        label=text,
        xalign=0,
        wrap=True,
        selectable=True,
        wrap_mode=Pango.WrapMode.WORD_CHAR,
    )


def input_labels(shown: Detail) -> list[Gtk.Label]:
    labels = []
    for name, value in shown.inputs:
        given = exact_label(f"{name}: {value}")
        given.add_css_class("harness-step-input")
        labels.append(given)
    return labels

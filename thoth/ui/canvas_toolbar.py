"""The Canvas's toolbar: a button for each kind of thing it shows."""

from collections.abc import Callable

from gi.repository import Gtk

from thoth.ui.flat_button import flat_button


def canvas_toolbar(
    *,
    files: Callable[[], None],
    changes: Callable[[], None],
    terminal: Callable[[], None],
    browser: Callable[[], None],
) -> Gtk.Box:
    """A button for each kind of thing the Canvas shows, files first."""
    toolbar = Gtk.Box(spacing=4, halign=Gtk.Align.END)
    toolbar.add_css_class("harness-canvas-toolbar")
    for icon, tip, act in (
        ("folder-symbolic", "Files", files),
        ("osiris-changes-symbolic", "Changes", changes),
        ("utilities-terminal-symbolic", "Terminal", terminal),
        ("web-browser-symbolic", "Browser", browser),
    ):
        toolbar.append(flat_button(icon, tip, act))
    return toolbar

"""The Canvas's toolbar, which the window puts at the top bar's right."""

from collections.abc import Callable

from gi.repository import Gtk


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
        button = Gtk.Button(icon_name=icon, tooltip_text=tip)
        button.add_css_class("flat")
        button.connect("clicked", lambda _b, a=act: a())
        toolbar.append(button)
    return toolbar

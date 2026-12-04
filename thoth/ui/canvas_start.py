"""What the Canvas shows with nothing open."""

from collections.abc import Callable

from gi.repository import Adw, Gtk


def start_page(*, terminal: Callable[[], None], page: Callable[[], None]) -> Gtk.Widget:
    """What can be open, and two ways to start."""
    start = Adw.StatusPage(
        icon_name="view-dual-symbolic",
        title="Nothing open yet",
        description="Files, changes, terminals and pages open "
        "here, from the toolbar or as Osiris works.",
        vexpand=True,
        hexpand=True,
    )
    start.add_css_class("compact")
    start.add_css_class("harness-canvas-start")
    start.add_css_class("harness-canvas-group")
    ways = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
    for label, act in (("Open a terminal", terminal), ("Open a page", page)):
        button = Gtk.Button(label=label)
        button.add_css_class("pill")
        button.connect("clicked", lambda _b, a=act: a())
        ways.append(button)
    start.set_child(ways)
    return start

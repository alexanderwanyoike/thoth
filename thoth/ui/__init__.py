"""Thoth's window: the drawer, its pages and its cards, drawn with GTK 4.

It is the only package that imports GTK, and only the composition root,
thoth.bootstrap, imports it. Much of the window's logic is still here. That
logic will move into presenters, so that the window only draws.
"""

import gi

# Every module here imports gi.repository, and this runs before any of them.
gi.require_versions(
    {
        "Adw": "1",
        "Gdk": "4.0",
        "GdkX11": "4.0",
        "Graphene": "1.0",
        "Gsk": "4.0",
        "Gtk": "4.0",
        "GtkSource": "5",
        "Vte": "3.91",
        "WebKit": "6.0",
    }
)

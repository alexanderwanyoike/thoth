"""Thoth's window: the drawer, its pages and its cards, drawn with GTK 4.

It draws and decides nothing; what it shows comes from the modules below it.
It is the only package that imports GTK, and no module imports it.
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

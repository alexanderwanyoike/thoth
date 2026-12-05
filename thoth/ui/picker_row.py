"""A row of the message box's picker: what an entry is, and what it says."""

from gi.repository import Gtk, Pango

from thoth.picker import Entry

#: Each kind of entry's icon.
ICONS = {
    "file": "text-x-generic-symbolic",
    "resource": "insert-link-symbolic",
    "connector": "network-server-symbolic",
    "skill": "applications-science-symbolic",
    "command": "system-run-symbolic",
}


class PickerRow(Gtk.ListBoxRow):
    def __init__(self, entry: Entry) -> None:
        line = Gtk.Box(spacing=10)
        icon = Gtk.Image(icon_name=ICONS[entry.kind])
        icon.add_css_class("harness-picker-icon")
        line.append(icon)
        label = Gtk.Label(
            label=entry.label,
            xalign=0,
            max_width_chars=28,
            ellipsize=Pango.EllipsizeMode.START,
        )
        label.add_css_class("harness-picker-label")
        line.append(label)
        if entry.description:
            about = Gtk.Label(
                label=entry.description,
                xalign=0,
                hexpand=True,
                max_width_chars=1,
                ellipsize=Pango.EllipsizeMode.END,
            )
            about.add_css_class("harness-meta")
            line.append(about)
        super().__init__(child=line)
        self.entry = entry

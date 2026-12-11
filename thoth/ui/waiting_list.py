"""Messages sent while Osiris works, each until it reaches Osiris, with Edit
and Remove."""

from collections.abc import Callable

from gi.repository import Gtk, Pango

from thoth.conversations import Waiting


class WaitingList(Gtk.Box):
    def __init__(
        self,
        *,
        on_edit: Callable[[str], None],
        on_remove: Callable[[str], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._on_edit, self._on_remove = on_edit, on_remove

    def show_messages(self, waiting: list[Waiting], why_not: str = "") -> None:
        """With ``why_not``, the Engine cannot take a message back, so the
        list says so once instead of offering Edit and Remove."""
        while (row := self.get_first_child()) is not None:
            self.remove(row)
        for message in waiting:
            row = Gtk.Box(spacing=6)
            row.add_css_class("harness-waiting")
            label = Gtk.Label(
                label=message.text,
                xalign=0,
                hexpand=True,
                ellipsize=Pango.EllipsizeMode.END,
            )
            row.append(label)
            self.append(row)
            if why_not:
                continue
            for name, act in (("Edit", self._on_edit), ("Remove", self._on_remove)):
                button = Gtk.Button(label=name)
                button.add_css_class("flat")
                button.connect("clicked", lambda _b, m=message.message, a=act: a(m))
                row.append(button)
        if waiting and why_not:
            note = Gtk.Label(label=why_not, xalign=0, wrap=True)
            note.add_css_class("harness-meta")
            self.append(note)

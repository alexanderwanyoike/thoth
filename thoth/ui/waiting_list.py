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

    def show_messages(self, waiting: list[Waiting]) -> None:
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
            for name, act in (("Edit", self._on_edit), ("Remove", self._on_remove)):
                button = Gtk.Button(label=name)
                button.add_css_class("flat")
                button.connect("clicked", lambda _b, m=message.message, a=act: a(m))
                row.append(button)
            self.append(row)

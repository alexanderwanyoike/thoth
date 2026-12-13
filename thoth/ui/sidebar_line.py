"""A row of the sidebar: New conversation, New project, a Project or a
Conversation."""

from gi.repository import Gtk, Pango

from thoth.status import Status


class SidebarLine(Gtk.ListBoxRow):
    """``action`` is a session to open, "new", "new-project", or None for a
    Project's line; what else the line shows is appended to ``box``."""

    def __init__(self, text: str, *, icon: str | None, action: str | None) -> None:
        self.box = Gtk.Box()
        if icon:
            self.box.append(Gtk.Image(icon_name=icon))
        self.title = Gtk.Label(
            label=text,
            xalign=0,
            hexpand=True,
            ellipsize=Pango.EllipsizeMode.END,
            single_line_mode=True,
        )
        self.box.append(self.title)
        super().__init__(
            child=self.box,
            selectable=action not in (None, "new", "new-project"),
        )
        self.action = action

    def describe(self, model: str | None, status: Status | None) -> None:
        details = [s for s in (model, status.value if status else None) if s]
        self.set_tooltip_text(", ".join(details) or None)
        name = ", ".join([self.title.get_text(), *details])
        self.update_property([Gtk.AccessibleProperty.LABEL], [name])

"""A row of the sidebar: New conversation, New project, a Project or a
Conversation."""

from gi.repository import Gtk, Pango


class SidebarLine(Gtk.ListBoxRow):
    """``action`` is a session to open, "new", "new-project", or None for a
    Project's line; what else the line shows is appended to ``box``."""

    def __init__(
        self, text: str, *, icon: str | None, action: str | None, indent: int
    ) -> None:
        self.box = Gtk.Box(spacing=8, margin_start=indent)
        if icon:
            self.box.append(Gtk.Image(icon_name=icon))
        self.title = Gtk.Label(
            label=text, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END
        )
        self.box.append(self.title)
        super().__init__(
            child=self.box,
            selectable=action not in (None, "new", "new-project"),
            activatable=action is not None,
        )
        self.action = action

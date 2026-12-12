"""The sidebar of Expanded: past Conversations grouped by Project.
Quiet on purpose: no counts or previews, only a spinner while Osiris works
and a dot for an answer not yet seen.

What it shows is decided in thoth/ui/history_presenter.py, where it is
tested.
"""

from collections.abc import Callable
from functools import partial

from gi.repository import Gtk

from thoth.ui.history_presenter import ConversationRow, SidebarView
from thoth.ui.sidebar_actions import SidebarActions
from thoth.ui.sidebar_line import SidebarLine

#: How far a Conversation is set in under its Project.
INDENT = 26


class Sidebar(Gtk.Box):
    def __init__(self, actions: SidebarActions):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.add_css_class("harness-sidebar")
        self._actions = actions
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.list.add_css_class("navigation-sidebar")
        self.list.connect("row-activated", self._activated)
        self.append(
            Gtk.ScrolledWindow(
                child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER
            )
        )
        self.show_history(SidebarView((), ()))

    def show_history(self, view: SidebarView) -> None:
        self.list.remove_all()
        self._row("New conversation", icon="list-add-symbolic", action="new")
        self._row("New project", icon="folder-new-symbolic", action="new-project")
        if view.projects:
            self._heading("Projects")
            for project in view.projects:
                row = self._row(project.name, icon="folder-symbolic", action=None)
                start = Gtk.Button(
                    icon_name="list-add-symbolic",
                    tooltip_text=f"New conversation in {project.name}",
                )
                start.add_css_class("flat")
                start.connect(
                    "clicked", lambda _b, f=project.folder: self._actions.new_in(f)
                )
                row.box.append(start)
                _more(
                    row,
                    (
                        "Remove from sidebar",
                        partial(self._actions.remove_project, project.folder),
                    ),
                )
                for conversation in project.conversations:
                    self._conversation(conversation, indent=INDENT)
        if view.loose:
            self._heading("Conversations")
            for conversation in view.loose:
                self._conversation(conversation, indent=0)

    def _row(
        self, text: str, *, icon: str | None, action: str | None, indent: int = 0
    ) -> SidebarLine:
        row = SidebarLine(text, icon=icon, action=action, indent=indent)
        self.list.append(row)
        return row

    def _heading(self, text: str) -> None:
        label = Gtk.Label(label=text, xalign=0)
        label.add_css_class("harness-meta")
        row = Gtk.ListBoxRow(child=label, selectable=False, activatable=False)
        row.add_css_class("harness-sidebar-heading")
        self.list.append(row)

    def _conversation(self, conversation: ConversationRow, *, indent: int) -> None:
        title, session = conversation.title, conversation.session
        row = self._row(title, icon=None, action=session, indent=indent)
        status = conversation.status
        if conversation.unread:
            row.title.add_css_class("harness-unread")
        if status is not None:
            shown = Gtk.Label(label=status.value, valign=Gtk.Align.CENTER)
            shown.add_css_class("harness-status")
            shown.add_css_class(status.name.lower())
            row.box.append(shown)
        _more(
            row,
            ("Archive", lambda: self._actions.archive(session)),
            ("Delete…", lambda: self._actions.delete(session, title)),
        )
        if conversation.current:
            self.list.select_row(row)

    def _activated(self, _list: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        if not isinstance(row, SidebarLine):
            return
        if row.action == "new":
            self._actions.new()
        elif row.action == "new-project":
            self._actions.new_project()
        elif row.action is not None:
            self._actions.open_past(row.action)


def _more(row: SidebarLine, *choices: tuple[str, Callable[[], None]]) -> None:
    actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    for label, act in choices:
        choice = Gtk.Button(label=label)
        choice.add_css_class("flat")
        choice.connect("clicked", lambda _b, act=act: act())
        actions.append(choice)
    more = Gtk.MenuButton(
        icon_name="view-more-symbolic",
        tooltip_text="More",
        popover=Gtk.Popover(child=actions),
    )
    more.add_css_class("flat")
    row.box.append(more)

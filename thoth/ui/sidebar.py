"""The sidebar of Expanded: past Conversations grouped by Project."""

from collections.abc import Callable
from functools import partial
from pathlib import Path

from gi.repository import Gtk

from thoth.model_menu import KnownModels
from thoth.status import Status
from thoth.ui.history_presenter import ConversationRow, SidebarView
from thoth.ui.sidebar_actions import SidebarActions
from thoth.ui.sidebar_line import SidebarLine
from thoth.ui.sidebar_mark import conversation_mark, status_icon


def _structure_of(view: SidebarView) -> object:
    """Layout identity: projects, folds, headings, and ordered (session, title)."""
    projects = tuple(
        (
            p.name,
            p.folder,
            p.folded,
            p.status,
            tuple((c.session, c.title) for c in p.conversations),
        )
        for p in view.projects
    )
    loose = (
        bool(view.loose or view.loose_folded),
        view.loose_folded,
        view.loose_status,
        tuple((c.session, c.title) for c in view.loose),
    )
    return projects, loose


def _rows_in(view: SidebarView) -> list[ConversationRow]:
    rows = [c for project in view.projects for c in project.conversations]
    if view.loose or view.loose_folded:
        rows.extend(view.loose)
    return rows


class Sidebar(Gtk.Box):
    def __init__(self, actions: SidebarActions):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.add_css_class("harness-sidebar")
        self._actions = actions
        self._headings: dict[Gtk.ListBoxRow, Path | None] = {}
        self._known = KnownModels()
        self._conversations: dict[SidebarLine, ConversationRow] = {}
        self._by_session: dict[str, SidebarLine] = {}
        self._last_view: SidebarView | None = None
        self._last_structure: object = None
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.list.add_css_class("navigation-sidebar")
        self.list.connect("row-activated", self._activated)
        self.append(
            Gtk.ScrolledWindow(
                child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER
            )
        )
        self.show_history(SidebarView((), ()))

    def show_models(self, known: KnownModels) -> None:
        self._known = known
        for row, conversation in self._conversations.items():
            self._replace_mark(row, conversation)

    def _replace_mark(self, row: SidebarLine, conversation: ConversationRow) -> None:
        mark = row.box.get_first_child()
        assert mark is not None
        row.box.remove(mark)
        self._show_model(row, conversation)

    def _show_model(self, row: SidebarLine, conversation: ConversationRow) -> None:
        name, maker = conversation.model_details(self._known)
        row.describe(name, conversation.status)
        row.box.prepend(conversation_mark(maker, conversation.status))

    def show_history(self, view: SidebarView) -> None:
        if view == self._last_view:
            return
        structure = _structure_of(view)
        if self._last_view is not None and structure == self._last_structure:
            self._update_in_place(view)
            self._last_view = view
            return
        self._rebuild(view, structure)

    def _update_in_place(self, view: SidebarView) -> None:
        selected: SidebarLine | None = None
        for conversation in _rows_in(view):
            row = self._by_session[conversation.session]
            previous = self._conversations[row]
            self._conversations[row] = conversation
            if conversation.unread != previous.unread:
                if conversation.unread:
                    row.title.add_css_class("harness-unread")
                else:
                    row.title.remove_css_class("harness-unread")
            if (conversation.status, conversation.model) != (
                previous.status,
                previous.model,
            ):
                self._replace_mark(row, conversation)
            if conversation.current:
                selected = row
        if selected is not None:
            self.list.select_row(selected)
        else:
            self.list.unselect_all()

    def _rebuild(self, view: SidebarView, structure: object) -> None:
        self._headings.clear()
        self._conversations.clear()
        self._by_session.clear()
        self.list.remove_all()
        self._row("New conversation", icon="list-add-symbolic", action="new")
        self._row("New project", icon="folder-new-symbolic", action="new-project")
        for project in view.projects:
            row = self._heading(
                project.name, project.folder, project.folded, project.status
            )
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
                self._conversation(conversation)
        if view.loose or view.loose_folded:
            self._heading("Conversations", None, view.loose_folded, view.loose_status)
            for conversation in view.loose:
                self._conversation(conversation)
        self._last_view = view
        self._last_structure = structure

    def _row(self, text: str, *, icon: str | None, action: str | None) -> SidebarLine:
        row = SidebarLine(text, icon=icon, action=action)
        self.list.append(row)
        return row

    def _heading(
        self, text: str, folder: Path | None, folded: bool, status: Status | None
    ) -> SidebarLine:
        icon = "pan-end-symbolic" if folded else "pan-down-symbolic"
        row = self._row(text, icon=icon, action=None)
        self._headings[row] = folder
        row.update_state([Gtk.AccessibleState.EXPANDED], [int(not folded)])
        row.add_css_class("harness-sidebar-heading")
        if status is not None:
            row.describe(None, status)
            row.title.set_hexpand(False)
            mark = status_icon(status)
            mark.set_hexpand(True)
            mark.set_halign(Gtk.Align.START)
            row.box.append(mark)
        return row

    def _conversation(self, conversation: ConversationRow) -> None:
        title, session = conversation.title, conversation.session
        row = self._row(title, icon=None, action=session)
        self._conversations[row] = conversation
        self._by_session[session] = row
        self._show_model(row, conversation)
        row.add_css_class("harness-sidebar-conversation")
        if conversation.unread:
            row.title.add_css_class("harness-unread")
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
        if row in self._headings:
            folder = self._headings[row]
            self._actions.fold(folder)
            for heading, group in self._headings.items():
                if group == folder:
                    heading.grab_focus()
                    break
        elif row.action == "new":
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

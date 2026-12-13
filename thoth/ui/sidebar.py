"""The sidebar of Expanded: past Conversations grouped by Project."""

from collections.abc import Callable
from pathlib import Path

from gi.repository import Gtk

from thoth.model_menu import KnownModels
from thoth.status import Status
from thoth.ui.history_presenter import ConversationRow, SidebarView
from thoth.ui.sidebar_line import SidebarLine
from thoth.ui.sidebar_mark import conversation_mark, status_icon


class Sidebar(Gtk.Box):
    def __init__(
        self,
        *,
        on_open: Callable[[str], None],
        on_new: Callable[[Path | None], None],
        on_archive: Callable[[str], None],
        on_delete: Callable[[str, str], None],
        on_fold: Callable[[Path | None], None],
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.add_css_class("harness-sidebar")
        self._on_open = on_open
        self._on_new = on_new
        self._on_archive = on_archive
        self._on_delete = on_delete
        self._on_fold = on_fold
        self._headings: dict[Gtk.ListBoxRow, Path | None] = {}
        self._known = KnownModels()
        self._conversations: dict[SidebarLine, ConversationRow] = {}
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
            mark = row.box.get_first_child()
            assert mark is not None
            row.box.remove(mark)
            self._show_model(row, conversation)

    def _show_model(self, row: SidebarLine, conversation: ConversationRow) -> None:
        name, maker = conversation.model_details(self._known)
        row.describe(name, conversation.status)
        row.box.prepend(conversation_mark(maker, conversation.status))

    def show_history(self, view: SidebarView) -> None:
        self._headings.clear()
        self._conversations.clear()
        self.list.remove_all()
        self._row("New conversation", icon="list-add-symbolic", action="new")
        for project in view.projects:
            row = self._heading(
                project.name, project.folder, project.folded, project.status
            )
            start = Gtk.Button(
                icon_name="list-add-symbolic",
                tooltip_text=f"New conversation in {project.name}",
            )
            start.add_css_class("flat")
            start.connect("clicked", lambda _b, f=project.folder: self._on_new(f))
            row.box.append(start)
            for conversation in project.conversations:
                self._conversation(conversation)
        if view.loose or view.loose_folded:
            self._heading("Conversations", None, view.loose_folded, view.loose_status)
            for conversation in view.loose:
                self._conversation(conversation)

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
        self._show_model(row, conversation)
        row.add_css_class("harness-sidebar-conversation")
        if conversation.unread:
            row.title.add_css_class("harness-unread")
        actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for label, act in (
            ("Archive", lambda: self._on_archive(session)),
            ("Delete…", lambda: self._on_delete(session, title)),
        ):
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
        if conversation.current:
            self.list.select_row(row)

    def _activated(self, _list: Gtk.ListBox, row: Gtk.ListBoxRow) -> None:
        if not isinstance(row, SidebarLine):
            return
        if row in self._headings:
            folder = self._headings[row]
            self._on_fold(folder)
            for heading, group in self._headings.items():
                if group == folder:
                    heading.grab_focus()
                    break
        elif row.action == "new":
            self._on_new(None)
        elif row.action is not None:
            self._on_open(row.action)

"""The drawer: Thoth's one window, Compact or Expanded, with the
Conversation, the sidebar and the Canvas."""

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from gi.repository import Adw, Gdk, GdkX11, GLib, GObject, Gtk

from thoth.conversations import Turn
from thoth.engine import FileChange
from thoth.programs import Program
from thoth.style import ring_colours, token_colours
from thoth.ui.answer_embed import fetch_through
from thoth.ui.breakpoints import responsive
from thoth.ui.browser import Page
from thoth.ui.canvas import Canvas
from thoth.ui.canvas_tools import CanvasTools
from thoth.ui.code_page import open_in_code
from thoth.ui.composer import Composer
from thoth.ui.conversation_panel import ConversationPanel
from thoth.ui.embed_source import EmbedSource
from thoth.ui.go_back_choices import GoBackChoices
from thoth.ui.history_presenter import SidebarView
from thoth.ui.project_menu import ProjectMenu
from thoth.ui.project_presenter import project_button
from thoth.ui.resize_edge import ResizeEdge
from thoth.ui.settings_page import settings_page
from thoth.ui.sidebar import Sidebar
from thoth.ui.sidebar_actions import SidebarActions
from thoth.ui.surface import surface
from thoth.ui.terminal import Terminal
from thoth.ui.top_bar import TopBar
from thoth.ui.transcript import Transcript
from thoth.ui.turn_cards import TurnCards
from thoth.ui.turn_view import TurnView
from thoth.ui.waiting_list import WaitingList
from thoth.widgets_place import GAP, place

if TYPE_CHECKING:
    # Only for the type checker: the application imports this file.
    from thoth.ui.app import Application

# Matches WIDTH in harness-drawer@osiris, which sizes the window to the
# monitor's full height.
WIDTH = 440

#: The widest the conversation grows, in pixels, however wide the drawer.
READABLE = 820

#: The top bar's title before the first question.
UNTITLED = "New conversation"


class Drawer(Gtk.ApplicationWindow):
    def __init__(self, app: Application):
        super().__init__(application=app, title="Osiris", decorated=False)
        self.app = app
        self.add_css_class("harness-drawer")
        self.set_default_size(WIDTH, 800)
        self.connect("realize", self._realize)

        # Deep agentic work wants the whole screen; the drawer comes back after.
        self.expanded = False
        header = self._header = self._top_bar()

        self.transcript = Transcript(
            turns=lambda: self.app.conversation.turns, readable=READABLE
        )
        composer = self.composer = Composer(
            app,
            on_refresh=self.refresh,
            on_providers=self.show_providers,
            on_models=lambda known: self.sidebar.show_models(known),
            project_menu=ProjectMenu(
                on_chosen=lambda folder: self.app.new_conversation(folder),
                on_new=lambda: self.app.history.ask_to_create_project(
                    then=self.app.new_conversation
                ),
            ),
        )
        # The composer's parts the application reaches through the window.
        self.entry, self.picker = composer.entry, composer.picker

        self.footer = Gtk.Label(xalign=0, wrap=True)
        self.footer.add_css_class("harness-meta")
        self.footer.add_css_class("harness-footer")

        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        #: Messages sent while Osiris works, until each reaches it.
        self.waiting = WaitingList(
            on_edit=self._edit_waiting, on_remove=self._remove_waiting
        )
        bottom.append(self.waiting)
        bottom.append(composer)
        bottom.append(self.footer)
        chat = self._chat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        self.conversation_panel = ConversationPanel()
        self._restyle_colours()
        self.conversation_panel.connect("map", lambda _p: self.app.update_panel())
        railed = self.transcript
        # The Conversation's widgets go where there is room for them, never
        # over the messages: placed by _place_widgets as its size changes or
        # Thoth expands.
        self.conversation_panel.set_visible(False)
        railed.add_overlay(self.conversation_panel)
        # Told of every change in the Conversation's size, as a Box is not:
        # its layout manager allocates it without a size_allocate to hook.
        sized = Gtk.DrawingArea(can_target=False)
        sized.connect(
            "resize",
            lambda _a, _w, _h: GLib.idle_add(self._place_once),
        )
        railed.add_overlay(sized)
        self.panel_toggle.connect("toggled", lambda _b: self._place_widgets())
        chat.append(railed)
        self.composer_clamp = Adw.Clamp(maximum_size=READABLE, child=bottom)
        chat.append(self.composer_clamp)
        self.canvas = self._canvas()
        # The Conversation keeps its width and the Canvas gets the width that
        # the window gains. If both sides resize in proportion, the narrow
        # drawer can leave the split at its full width, and then the Canvas
        # does not show.
        body = Gtk.Paned(
            start_child=chat,
            end_child=self.canvas,
            shrink_start_child=False,
            resize_start_child=False,
            resize_end_child=True,
            wide_handle=False,
            position=480,
        )
        self.pages = Gtk.Stack(
            vexpand=True, transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT
        )
        self.pages.add_named(body, "chat")
        self.split = self._split_with_sidebar()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(header)
        box.append(self.split)
        layout = responsive(
            box,
            canvas_toggle=self.canvas_toggle,
            split=self.split,
            sidebar_toggle=self.sidebar_toggle,
        )
        # The drawer is anchored to the right edge, so its left edge resizes
        # it; the window manager does the dragging.
        self.resize_handle = ResizeEdge(self)
        frame = Gtk.Box()
        frame.append(self.resize_handle)
        frame.append(surface(layout))
        self.set_child(frame)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self.connect("close-request", self._close_request)

    def _top_bar(self) -> TopBar:
        """The top bar, and its parts the window itself works with."""
        header = TopBar(
            untitled=UNTITLED,
            on_new=lambda: self.app.new_conversation(),
            on_expand=self._toggle_expanded,
            on_settings=self.show_providers,
        )
        self.sidebar_toggle, self.title = header.sidebar_toggle, header.title
        self.panel_toggle, self.canvas_toggle = (
            header.panel_toggle,
            header.canvas_toggle,
        )
        self.expand_button = header.expand_button
        self.canvas_toggle.connect("toggled", self._canvas_toggled)
        self.canvas_toggle.connect("notify::visible", self._show_canvas_if_toggled)
        return header

    def _canvas(self) -> Canvas:
        """The Canvas, hidden until opened. Its toolbar sits at the top bar's
        right, shown with the Canvas toggle; any of its buttons opens it."""
        self._pending_canvas: (
            tuple[list[tuple[Program, list[Path]]], str | None] | None
        ) = None
        canvas = Canvas(
            read=lambda path: path.read_text(errors="replace"),
            open_in_code=open_in_code,
            on_changes=lambda: self.app.question_changes.show_all_changes(),
            tools=CanvasTools(
                terminal=lambda folder: Terminal(
                    folder, self.app.look.theme, self.app.look_parts.palette
                ),
                page=lambda at, on_title: Page(at, on_title),
                home=getattr(self.app, "home", None),
            ),
            scheme=self.app.look.scheme,
        )
        canvas.set_visible(False)
        self._header.insert_child_after(canvas.toolbar, self.title)
        self.canvas_toggle.bind_property(
            "visible", canvas.toolbar, "visible", GObject.BindingFlags.SYNC_CREATE
        )
        button = canvas.toolbar.get_first_child()
        while button is not None:
            button.connect("clicked", lambda _b: self._open_canvas())
            button = button.get_next_sibling()
        return canvas

    def _split_with_sidebar(self) -> Adw.OverlaySplitView:
        """The pages beside the sidebar of past Conversations, which the
        sidebar toggle shows and hides."""
        self.sidebar = Sidebar(
            SidebarActions(
                open_past=lambda session: self._chosen(self.app.open_past, session),
                new=lambda: self._chosen(self.app.new_conversation),
                new_project=lambda: self.app.history.ask_to_create_project(),
                new_in=lambda folder: self._chosen(self.app.new_conversation, folder),
                remove_project=lambda folder: self.app.history.remove_project(folder),
                archive=lambda session: self.app.history.archive(session),
                delete=lambda session, title: self.app.history.ask_to_delete(
                    session, title
                ),
                fold=lambda folder: self.app.history.toggle(folder),
            )
        )
        split = Adw.OverlaySplitView(
            sidebar=self.sidebar,
            content=self.pages,
            min_sidebar_width=220,
            max_sidebar_width=280,
            vexpand=True,
        )
        self.sidebar_toggle.bind_property(
            "active",
            split,
            "show-sidebar",
            GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE,
        )
        self.sidebar_toggle.set_active(True)
        return split

    def draft(self, text: str) -> None:
        self.composer.draft(text)

    def _place_once(self) -> bool:
        self._place_widgets()
        return GLib.SOURCE_REMOVE

    def _toggle_expanded(self, _button: Gtk.Button) -> None:
        self.expanded = not self.expanded
        self.app.expand(self.expanded)
        self.expand_button.set_icon_name(
            "xsi-go-next-symbolic" if self.expanded else "xsi-go-previous-symbolic"
        )
        self.expand_button.set_tooltip_text(
            "Back to the drawer" if self.expanded else "Expand"
        )
        self._place_widgets()

    def _realize(self, _window: Gtk.Widget) -> None:
        # Kept out of the dock and the window switcher: it is reached from
        # Super+A and the panel button, and an entry for it in Plank would
        # read as a second, separate application.
        surface = self.get_surface()
        assert surface is not None, "a realized window has a surface"
        if isinstance(surface, GdkX11.X11Surface):
            surface.set_skip_taskbar_hint(True)
            surface.set_skip_pager_hint(True)
        surface.connect("notify::state", self._surface_state)

    def _surface_state(self, surface: Gdk.Toplevel, _spec: GObject.ParamSpec) -> None:
        """Minimised by the desktop, as by show desktop, and not by Thoth."""
        if surface.get_state() & Gdk.ToplevelState.MINIMIZED:
            self.hidden()

    def _key(
        self,
        _controller: Gtk.EventControllerKey,
        keyval: int,
        _code: int,
        _state: Gdk.ModifierType,
    ) -> bool:
        if keyval == Gdk.KEY_Escape:
            self.app.close_drawer()
            return True
        return False

    def _close_request(self, _window: Gtk.Window) -> bool:
        self.app.close_drawer()
        return True

    def show_providers(self) -> None:
        old = self.pages.get_child_by_name("providers")
        if old is not None:
            self.pages.remove(old)
        holder = settings_page(
            self.app, on_back=lambda: self.pages.set_visible_child_name("chat")
        )
        self.pages.add_named(
            Gtk.ScrolledWindow(child=holder, vexpand=True), "providers"
        )
        self.pages.set_visible_child_name("providers")

    def summon(self) -> None:
        self.present()
        if not self.app.admin_cards.focus(self.app.conversation.session):
            self.entry.grab_focus()

    def hidden(self) -> None:
        """Put away what floats beside the drawer, which would otherwise stay
        on the desktop without it, and stop what plays: the drawer is slid
        away and minimised, never hidden, so its videos are never unmapped."""
        self.composer.model_menu.popdown()
        self.transcript.videos.pause()

    def _chosen[*Ts](self, act: Callable[[*Ts], object], *args: *Ts) -> None:
        """Act on a choice in the sidebar; narrow, the list then folds away."""
        act(*args)
        if self.split.get_collapsed():
            self.sidebar_toggle.set_active(False)

    def open_page(self, at: str) -> None:
        self.canvas.open_page(at)

    def show_changes(
        self,
        question: str,
        files: tuple[FileChange, ...],
        on_comment: Callable[[str, tuple[int, int], str], None],
        conversation: str | None = None,
    ) -> None:
        self.canvas.show_changes(question, files, on_comment, conversation)
        self.canvas_toggle.set_sensitive(True)
        self.canvas_toggle.set_active(True)

    def show_canvas(
        self,
        programs: list[tuple[Program, list[Path]]],
        conversation: str | None = None,
    ) -> None:
        """What the Conversation made; the Canvas opens the first time there is
        something to show."""
        had = self.canvas_toggle.get_sensitive()
        self.canvas_toggle.set_sensitive(bool(programs))
        if programs and not had:
            self.canvas_toggle.set_active(True)
        elif not programs:
            self.canvas_toggle.set_active(False)
        if self.canvas.get_visible():
            self._pending_canvas = None
            self.canvas.show_programs(programs, conversation)
        else:
            self._pending_canvas = (programs, conversation)

    def _open_canvas(self) -> None:
        self.canvas_toggle.set_sensitive(True)
        self.canvas_toggle.set_active(True)

    def _canvas_toggled(self, toggle: Gtk.ToggleButton) -> None:
        # The Canvas takes the sidebar's room.
        self._show_canvas_if_toggled()
        self.sidebar_toggle.set_active(not toggle.get_active())

    def _show_canvas_if_toggled(self, *_args: object) -> None:
        # A breakpoint hides only the toggle: one setting the Canvas's own
        # visibility would restore, on widening, what it was before narrowing.
        toggle = self.canvas_toggle
        visible = toggle.get_visible() and toggle.get_active()
        self.canvas.set_visible(visible)
        if visible and self._pending_canvas is not None:
            programs, conversation = self._pending_canvas
            self._pending_canvas = None
            self.canvas.show_programs(programs, conversation)

    def show_history(self, view: SidebarView) -> None:
        self.sidebar.show_history(view)
        self._show_project()

    def _show_project(self) -> None:
        self.composer.project_menu.show_button(
            project_button(self.app.history.projects, self.app.conversation)
        )

    def clear(self) -> None:
        self.transcript.clear()

    def _restyle_colours(self) -> None:
        """What the Skin's stylesheet cannot colour: the picker's tokens and
        the context ring, drawn from the Theme's colours directly."""
        theme = self.app.look.theme
        self.picker.restyle(token_colours(theme))
        self.conversation_panel.restyle(ring_colours(theme))

    def redraw(self, turn: Turn) -> None:
        """One answer on screen, which refresh skips once it is not the newest."""
        look = self.app.look
        self.transcript.redraw(turn, look.style, look.scheme)

    def refresh(self, restyle: bool = False) -> None:
        conversation, look = self.app.conversation, self.app.look
        if restyle:
            self._restyle_colours()
        self.transcript.switch_session(conversation.session, conversation.turns)
        self.transcript.draw(
            conversation.turns,
            self._turn_view,
            look.style,
            look.scheme,
            restyle=restyle,
        )
        self.title.set_text(conversation.title or UNTITLED)
        self.composer.show_state(
            busy=conversation.busy,
            model=conversation.model_in_play(self.app.models.default),
            auto_mode=self.app.in_auto_mode,
            available=self.app.service_reached,
        )
        self._show_project()
        self.footer.set_text(self.app.footer_line())
        self.waiting.show_messages(conversation.waiting)
        self.transcript.follow()
        self.transcript.update_rail()

    def _turn_view(self, turn: Turn) -> TurnView:
        return TurnView(
            turn,
            TurnCards(
                program=self.app.program_cards.card,
                admin=lambda request: self.app.admin_cards.card(
                    request, session=self.app.conversation.session
                ),
                approval=self.app.permission_cards.approval_card,
                form=self.app.permission_cards.form_card,
                proposal=self.app.proposal_cards.card,
            ),
            GoBackChoices(
                edit=self.app.question_changes.ask_to_go_back,
                try_again=lambda shown: self.app.question_changes.ask_to_go_back(
                    shown, True
                ),
                may_go_back=lambda shown: self.app.conversation.can_go_back(shown),
                may_try_again=lambda shown: self.app.conversation.can_try_again(shown),
            ),
            embeds=EmbedSource(
                lambda: self.app.conversation.folder or self.app.home,
                fetch_through(
                    lambda: self.app.client.embeds,
                    self.app.background,
                ),
                self.transcript.videos,
                background=self.app.background,
            ),
        )

    def _place_widgets(self) -> None:
        """Float the widgets in the margin the messages leave, move the
        messages over for them, or leave them out, with their button."""
        panel = self.conversation_panel
        where, card = place(
            self._chat.get_width(), READABLE, self.expanded, panel.least()
        )
        panel.set_size_request(card, -1)
        self.panel_toggle.set_visible(where != "hidden")
        shown = self.panel_toggle.get_active() and where != "hidden"
        aside = card + 2 * GAP if shown and where == "beside" else 0
        self.transcript.clamp.set_margin_start(aside)
        self.composer_clamp.set_margin_start(aside)
        panel.set_visible(shown)

    def _remove_waiting(self, message: str) -> None:
        self.app.unqueue(message)
        self.refresh()

    def _edit_waiting(self, message: str) -> None:
        self.entry.get_buffer().set_text(self.app.unqueue(message))
        self.refresh()

"""The drawer: Thoth's one window, Compact or Expanded, with the
Conversation, the sidebar and the Canvas."""

from typing import TYPE_CHECKING

from gi.repository import Adw, Gdk, GdkX11, GLib, GObject, Graphene, Gtk, Pango

from thoth import __version__
from thoth.conversations import Turn
from thoth.rail import ticks
from thoth.style import ring_colours, token_colours
from thoth.ui.allowed_tab import AllowedTab
from thoth.ui.browser import Page
from thoth.ui.canvas import Canvas
from thoth.ui.code_page import open_in_code
from thoth.ui.composer_picker import Picker
from thoth.ui.connectors_page import ConnectorsPage
from thoth.ui.conversation_panel import ConversationPanel
from thoth.ui.history_presenter import SidebarView
from thoth.ui.media_section import MediaSection
from thoth.ui.model_menu import ModelMenu
from thoth.ui.providers import ProvidersPage
from thoth.ui.rail import Rail
from thoth.ui.render import TurnView
from thoth.ui.sidebar import Sidebar
from thoth.ui.skills_tab import SkillsTab
from thoth.ui.terminal import Terminal
from thoth.where import project_name
from thoth.widgets_place import GAP, place

if TYPE_CHECKING:
    # Only for the type checker: the application imports this file.
    from thoth.ui.app import Application

# Matches WIDTH in harness-drawer@osiris, which sizes the window to the
# monitor's full height.
WIDTH = 440

#: The widest the conversation grows, in pixels, however wide the drawer.
READABLE = 820

#: Narrower than this the drawer is Compact: the sidebar folds away behind its
#: toggle (CONTEXT.md).
COMPACT_BELOW = "max-width: 760sp"

#: Narrower than this there is no room for the Canvas; the cards under each
#: answer carry the same things.
NO_CANVAS_BELOW = "max-width: 1100sp"

#: The top bar's title before the first question.
UNTITLED = "New conversation"

#: What Allow everything does, said where it is switched.
ALLOW_EVERYTHING = (
    "Osiris goes ahead without asking, unless one of your rules "
    "denies it. A command with sudo still asks for your password."
)


class Drawer(Gtk.ApplicationWindow):
    def __init__(self, app: Application):
        super().__init__(application=app, title="Osiris", decorated=False)
        self.app = app
        self.add_css_class("harness-drawer")
        self.set_default_size(WIDTH, 800)
        self.connect("realize", self._realize)

        self.sidebar_toggle = Gtk.ToggleButton(
            icon_name="sidebar-show-symbolic", tooltip_text="Conversations"
        )
        self.sidebar_toggle.add_css_class("flat")
        new = Gtk.Button(icon_name="list-add-symbolic", tooltip_text="New conversation")
        new.add_css_class("flat")
        new.connect("clicked", lambda _b: self.app.new_conversation())
        self.title = Gtk.Label(
            label=UNTITLED, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END
        )
        self.title.add_css_class("harness-title")
        providers_button = Gtk.Button(
            icon_name="open-menu-symbolic", tooltip_text="Providers and accounts"
        )
        providers_button.add_css_class("flat")
        providers_button.connect("clicked", lambda _b: self.show_providers())
        # Deep agentic work wants the whole screen; the drawer comes back after.
        self.expanded = False
        self.expand_button = Gtk.Button(
            icon_name="xsi-go-previous-symbolic", tooltip_text="Expand"
        )
        self.expand_button.add_css_class("flat")
        self.expand_button.connect("clicked", self._toggle_expanded)
        header = self._header = Gtk.Box(spacing=8)
        header.add_css_class("harness-header")
        header.append(self.sidebar_toggle)
        header.append(new)
        # Shown only where the widgets can be: see _place_widgets.
        self.panel_toggle = Gtk.ToggleButton(
            icon_name="view-grid-symbolic",
            tooltip_text="This Conversation",
            visible=False,
        )
        self.panel_toggle.add_css_class("flat")
        header.append(self.panel_toggle)
        header.append(self.title)
        self.canvas_toggle = Gtk.ToggleButton(
            icon_name="sidebar-show-right-symbolic",
            tooltip_text="Canvas",
            sensitive=False,
        )
        self.canvas_toggle.add_css_class("flat")
        self.canvas_toggle.connect("toggled", self._canvas_toggled)
        self.canvas_toggle.connect("notify::visible", self._show_canvas_if_toggled)
        header.append(self.canvas_toggle)
        header.append(self.expand_button)
        header.append(providers_button)

        self.turns = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=18,
            valign=Gtk.Align.END,
            vexpand=True,
            margin_top=12,
            margin_bottom=12,
        )
        self.views: list[TurnView] = []
        # Expanded to the whole screen, lines stay a readable length.
        self.transcript_clamp = Adw.Clamp(maximum_size=READABLE, child=self.turns)
        self.scroller = Gtk.ScrolledWindow(
            child=self.transcript_clamp,
            vexpand=True,
            hscrollbar_policy=Gtk.PolicyType.NEVER,
        )

        self.entry = Gtk.TextView(
            wrap_mode=Gtk.WrapMode.WORD_CHAR,
            accepts_tab=False,
            hexpand=True,
            top_margin=6,
            bottom_margin=6,
        )
        self.entry.add_css_class("harness-input")
        placeholder = Gtk.Label(
            label="Ask Osiris",
            xalign=0,
            valign=Gtk.Align.START,
            margin_top=6,
            can_target=False,
        )
        placeholder.add_css_class("harness-meta")
        self.entry.get_buffer().connect(
            "changed", lambda b: placeholder.set_visible(b.get_char_count() == 0)
        )
        enter = Gtk.EventControllerKey()
        enter.connect("key-pressed", self._composer_key)
        self.entry.add_controller(enter)
        typed = Gtk.Overlay(child=self.entry)
        typed.add_overlay(placeholder)

        self.model_label = Gtk.Label(ellipsize=Pango.EllipsizeMode.START)
        self.model_label.add_css_class("harness-meta")
        self.model_list = ModelMenu(
            on_chosen=self._model_chosen,
            on_providers=self._providers_chosen,
            on_close=lambda: self.model_menu.popdown(),
        )
        model_face = Gtk.Box(spacing=4)
        model_face.append(Gtk.Image(icon_name="pan-down-symbolic"))
        model_face.append(self.model_label)
        self.model_menu = Gtk.MenuButton(
            child=model_face,
            tooltip_text="Model",
            popover=Gtk.Popover(child=self.model_list, halign=Gtk.Align.END),
        )
        self.model_menu.add_css_class("flat")
        self.model_menu.connect("notify::active", self._models_shown)
        self.send = Gtk.Button(
            icon_name="go-up-symbolic", tooltip_text="Ask", valign=Gtk.Align.CENTER
        )
        self.send.add_css_class("harness-send")
        self.send.connect("clicked", self._send_or_stop)
        self.send_now = Gtk.Button(
            icon_name="media-skip-forward-symbolic",
            valign=Gtk.Align.CENTER,
            visible=False,
            tooltip_text="Send now: stop what Osiris is doing and take this instead",
        )
        self.send_now.add_css_class("flat")
        self.send_now.connect("clicked", self._cut_in)
        self.allow_everything = Gtk.Switch(
            active=self.app.in_auto_mode, valign=Gtk.Align.CENTER
        )
        self._allowing = self.allow_everything.connect(
            "notify::active", lambda s, _p: self.app.set_auto_mode(s.get_active())
        )
        allowing = Gtk.Label(label="Allow everything")
        allowing.add_css_class("harness-meta")
        self.allow_line = Gtk.Box(spacing=6, tooltip_text=ALLOW_EVERYTHING)
        self.allow_line.append(self.allow_everything)
        self.allow_line.append(allowing)
        controls = Gtk.Box(spacing=6)
        controls.append(Gtk.Box(hexpand=True))
        controls.append(self.allow_line)
        controls.append(self.model_menu)
        controls.append(self.send_now)
        controls.append(self.send)
        composer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        composer.add_css_class("harness-composer")
        composer.append(typed)
        composer.append(controls)
        self.picker = Picker(
            self.entry,
            self.app.offered,
            anchor=composer,
            on_open=lambda _sign: self.app.refresh_offers(),
        )

        self.footer = Gtk.Label(xalign=0, wrap=True)
        self.footer.add_css_class("harness-meta")
        self.footer.add_css_class("harness-footer")

        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        #: Messages sent while Osiris works, until each reaches it.
        self.waiting = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        bottom.append(self.waiting)
        bottom.append(composer)
        bottom.append(self.footer)
        chat = self._chat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        self.conversation_panel = ConversationPanel()
        self._restyle_colours()
        self.conversation_panel.connect("map", lambda _p: self.app.update_panel())
        self.rail = Rail(on_jump=self.rail_jump)
        self.rail.set_halign(Gtk.Align.END)
        self.rail.set_margin_top(12)
        self.rail.set_margin_bottom(12)
        # Clear of the scrollbar, which shows at the very edge while scrolling.
        self.rail.set_margin_end(10)
        railed = self._railed = Gtk.Overlay(child=self.scroller, vexpand=True)
        railed.add_overlay(self.rail)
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
            lambda _a, _w, _h: GLib.idle_add(lambda: self._place_widgets() or False),
        )
        railed.add_overlay(sized)
        self.panel_toggle.connect("toggled", lambda _b: self._place_widgets())
        chat.append(railed)
        rail_view = self.scroller.get_vadjustment()
        rail_view.connect("value-changed", lambda _a: self._update_rail())
        rail_view.connect("changed", lambda _a: self._update_rail())
        self.composer_clamp = Adw.Clamp(maximum_size=READABLE, child=bottom)
        chat.append(self.composer_clamp)
        self.canvas = Canvas(
            read=lambda path: path.read_text(errors="replace"),
            open_in_code=open_in_code,
            on_changes=lambda: self.app.show_all_changes(),
            terminal=lambda folder: Terminal(folder, self.app.look.theme),
            page=lambda at, on_title: Page(at, on_title),
            home=getattr(app, "home", None),
            scheme=app.look.scheme if app.look is not None else None,
        )
        self.canvas.set_visible(False)
        # The Canvas's toolbar sits at the top bar's right, shown with the
        # Canvas toggle; any of its buttons opens the Canvas.
        self._header.insert_child_after(self.canvas.toolbar, self.title)
        self.canvas_toggle.bind_property(
            "visible", self.canvas.toolbar, "visible", GObject.BindingFlags.SYNC_CREATE
        )
        button = self.canvas.toolbar.get_first_child()
        while button is not None:
            button.connect("clicked", lambda _b: self._open_canvas())
            button = button.get_next_sibling()
        body = Gtk.Paned(
            start_child=chat,
            end_child=self.canvas,
            shrink_start_child=False,
            resize_end_child=True,
            wide_handle=False,
            position=480,
        )
        self.pages = Gtk.Stack(
            vexpand=True, transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT
        )
        self.pages.add_named(body, "chat")
        self.sidebar = Sidebar(
            on_open=lambda session: self._chosen(self.app.open_past, session),
            on_new=lambda: self._chosen(self.app.new_conversation),
            on_new_in=lambda folder: self._chosen(self.app.new_conversation, folder),
            on_archive=lambda session: self.app.archive(session),
            on_delete=lambda session, title: self.app.ask_to_delete(session, title),
        )
        self.split = Adw.OverlaySplitView(
            sidebar=self.sidebar,
            content=self.pages,
            min_sidebar_width=220,
            max_sidebar_width=280,
            vexpand=True,
        )
        self.sidebar_toggle.bind_property(
            "active",
            self.split,
            "show-sidebar",
            GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE,
        )
        self.sidebar_toggle.set_active(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(header)
        box.append(self.split)
        layout = Adw.BreakpointBin(child=box, width_request=320, height_request=360)
        # Of the breakpoints that match, libadwaita applies only the last added,
        # so the narrower one comes last and repeats the wider one's setters.
        no_canvas = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(NO_CANVAS_BELOW))
        compact = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(COMPACT_BELOW))
        for breakpoint in (no_canvas, compact):
            breakpoint.add_setter(self.canvas_toggle, "visible", False)
        compact.add_setter(self.split, "collapsed", True)
        compact.add_setter(self.sidebar_toggle, "active", False)
        layout.add_breakpoint(no_canvas)
        layout.add_breakpoint(compact)
        # The Skin shapes this surface; the window around it stays transparent,
        # and children are clipped to the surface's rounded corners.
        surface = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, overflow=Gtk.Overflow.HIDDEN
        )
        surface.add_css_class("harness-surface")
        layout.set_vexpand(True)
        surface.append(layout)
        surface.set_hexpand(True)
        # The drawer is anchored to the right edge, so its left edge resizes
        # it; the window manager does the dragging.
        self.resize_handle = Gtk.Box(
            width_request=8, cursor=Gdk.Cursor.new_from_name("ew-resize")
        )
        drag = Gtk.GestureClick()
        drag.connect("pressed", self._begin_resize)
        self.resize_handle.add_controller(drag)
        frame = Gtk.Box()
        frame.append(self.resize_handle)
        frame.append(surface)
        self.set_child(frame)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self.connect("close-request", self._close_request)

    def draft(self, text: str) -> None:
        """Write a request in the input, for the person to read and send,
        after anything they had typed."""
        buffer = self.entry.get_buffer()
        typed = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
        buffer.set_text(f"{typed.rstrip()}\n\n{text}" if typed.strip() else text)
        self.entry.grab_focus()

    def _begin_resize(self, gesture, _presses, x, y) -> None:
        surface = self.get_surface()
        if surface is None:
            return
        found, point = self.resize_handle.compute_point(
            self, Graphene.Point().init(x, y)
        )
        if not found:
            return
        surface.begin_resize(
            Gdk.SurfaceEdge.WEST,
            gesture.get_current_event_device(),
            gesture.get_current_button(),
            point.x,
            point.y,
            gesture.get_current_event_time(),
        )

    def _toggle_expanded(self, _button) -> None:
        self.expanded = not self.expanded
        self.app.expand(self.expanded)
        self.expand_button.set_icon_name(
            "xsi-go-next-symbolic" if self.expanded else "xsi-go-previous-symbolic"
        )
        self.expand_button.set_tooltip_text(
            "Back to the drawer" if self.expanded else "Expand"
        )
        self._place_widgets()

    def _realize(self, _window) -> None:
        # Kept out of the dock and the window switcher: it is reached from
        # Super+A and the panel button, and an entry for it in Plank would
        # read as a second, separate application.
        surface = self.get_surface()
        if isinstance(surface, GdkX11.X11Surface):
            surface.set_skip_taskbar_hint(True)
            surface.set_skip_pager_hint(True)
        surface.connect("notify::state", self._surface_state)

    def _surface_state(self, surface, _spec) -> None:
        """Minimised by the desktop, as by show desktop, and not by Thoth."""
        if surface.get_state() & Gdk.ToplevelState.MINIMIZED:
            self.hidden()

    def _key(self, _controller, keyval, _code, _state) -> bool:
        if keyval == Gdk.KEY_Escape:
            self.app.close_drawer()
            return True
        return False

    def _close_request(self, _window) -> bool:
        self.app.close_drawer()
        return True

    def _ask(self) -> None:
        buffer = self.entry.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
        if text.strip():
            buffer.set_text("")
            self.app.ask(text.strip(), self.picker.references(text.strip()))

    def _composer_key(self, _controller, keyval, _code, state) -> bool:
        # Enter asks; Shift+Enter starts a new line.
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not (
            state & Gdk.ModifierType.SHIFT_MASK
        ):
            self._ask()
            return True
        return False

    def _send_or_stop(self, _button) -> None:
        if self.app.conversation.busy:
            self._hold_back()
            self.app.stop()
        else:
            self._ask()

    def _cut_in(self, _button) -> None:
        buffer = self.entry.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
        if text.strip():
            buffer.set_text("")
            self.app.send_now(text.strip(), self.picker.references(text.strip()))

    def _hold_back(self) -> None:
        """Messages still waiting go back to the composer, sent to no one."""
        held = [
            self.app.unqueue(waiting.message)
            for waiting in list(self.app.conversation.waiting)
        ]
        if held:
            self.entry.get_buffer().set_text("\n\n".join(held))
        self.refresh()

    def _models_shown(self, button, _spec) -> None:
        if not button.get_active():
            return
        self.model_list.search.set_text("")
        self.model_list.search.grab_focus()
        accounts = self.app.accounts
        in_use = self.app.conversation.model or self.app.models.default

        def found(gathered) -> None:
            models, providers = gathered
            self.model_list.show_models(models, in_use, providers)

        self.app.background(
            lambda: (accounts.models(), {p.id: p.name for p in accounts.providers()}),
            found,
        )

    def _model_chosen(self, chosen) -> None:
        self.model_menu.popdown()
        self.app.choose_model(chosen)
        self.refresh()

    def _providers_chosen(self) -> None:
        self.model_menu.popdown()
        self.show_providers()

    def show_providers(self) -> None:
        old = self.pages.get_child_by_name("providers")
        if old is not None:
            self.pages.remove(old)
        # A button takes an icon or a label, not both; ButtonContent holds both.
        back = Gtk.Button(
            child=Adw.ButtonContent(icon_name="go-previous-symbolic", label="Back"),
            halign=Gtk.Align.START,
        )
        back.add_css_class("flat")
        back.connect("clicked", lambda _b: self.pages.set_visible_child_name("chat"))
        page = ProvidersPage(
            self.app.accounts,
            background=self.app.background,
            open_page=self.app.open_page,
            later=lambda seconds, then: GLib.timeout_add_seconds(
                seconds, lambda: then() or False
            ),
            default=self.app.models.default,
            on_model_chosen=self.app.choose_model,
            auto_mode_on=self.app.in_auto_mode,
            on_auto_mode=self.app.set_auto_mode,
        )
        page.append(
            MediaSection(
                self.app.media_settings.connected,
                self.app.media_settings.save_key,
                self.app.media_settings.remove_key,
                self.app.media_settings.limit,
                self.app.media_settings.set_limit,
            )
        )
        connector_jobs = self.app.connector_jobs
        connectors = ConnectorsPage(
            read=connector_jobs.read,
            save=connector_jobs.save,
            remove=connector_jobs.remove,
            states=self.app.connector_states,
            background=self.app.background,
            later=lambda seconds, then: GLib.timeout_add_seconds(
                seconds, lambda: then() or False
            ),
            sign_in=self.app.accounts.connector_sign_in,
            sign_in_state=lambda attempt: self.app.accounts.sign_in_state(
                attempt.provider, attempt.attempt
            ),
            open_page=self.app.open_page,
        )
        tabs = Adw.ViewStack(vhomogeneous=False)
        tabs.add_titled_with_icon(
            page, "providers", "Models", "preferences-system-symbolic"
        )
        tabs.add_titled_with_icon(
            connectors, "connectors", "MCP", "network-server-symbolic"
        )
        skills = SkillsTab(
            read=self.app.read_skills,
            choice=self.app.skill_jobs.choice,
            choose=self.app.skill_jobs.choose,
            origin=self.app.skill_origin,
            background=self.app.background,
        )
        tabs.add_titled_with_icon(
            skills, "skills", "Skills", "applications-science-symbolic"
        )
        allowed = AllowedTab(
            read=self.app.read_saved_rules,
            remove=self.app.remove_saved_rule,
            project_name=lambda path: project_name(path, self.app.home),
            background=self.app.background,
        )
        tabs.add_titled_with_icon(
            allowed, "allowed", "Allowed", "security-high-symbolic"
        )
        switcher = Adw.InlineViewSwitcher(stack=tabs, halign=Gtk.Align.CENTER)
        holder = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_start=16,
            margin_end=16,
            margin_top=8,
        )
        holder.append(back)
        holder.append(switcher)
        holder.append(tabs)
        version = Gtk.Label(
            label=f"Version {__version__}", margin_top=12, margin_bottom=12
        )
        version.add_css_class("harness-meta")
        holder.append(version)
        self.pages.add_named(
            Gtk.ScrolledWindow(child=holder, vexpand=True), "providers"
        )
        self.pages.set_visible_child_name("providers")

    def summon(self) -> None:
        self.present()
        self.entry.grab_focus()

    def hidden(self) -> None:
        """Put away what floats beside the drawer, which would otherwise stay
        on the desktop without it."""
        self.model_menu.popdown()

    def _chosen(self, act, *args) -> None:
        """Act on a choice in the sidebar; narrow, the list then folds away."""
        act(*args)
        if self.split.get_collapsed():
            self.sidebar_toggle.set_active(False)

    def open_page(self, at: str) -> None:
        self.canvas.open_page(at)

    def show_changes(
        self, question: str, files, on_comment, conversation: str | None = None
    ) -> None:
        self.canvas.show_changes(question, files, on_comment, conversation)
        self.canvas_toggle.set_sensitive(True)
        self.canvas_toggle.set_active(True)

    def show_canvas(self, programs, conversation: str | None = None) -> None:
        """What the Conversation made; the Canvas opens the first time there is
        something to show."""
        had = self.canvas_toggle.get_sensitive()
        self.canvas.show(programs, conversation)
        self.canvas_toggle.set_sensitive(bool(programs))
        if programs and not had:
            self.canvas_toggle.set_active(True)
        elif not programs:
            self.canvas_toggle.set_active(False)

    def _open_canvas(self) -> None:
        self.canvas_toggle.set_sensitive(True)
        self.canvas_toggle.set_active(True)

    def _canvas_toggled(self, toggle) -> None:
        # The Canvas takes the sidebar's room.
        self._show_canvas_if_toggled()
        self.sidebar_toggle.set_active(not toggle.get_active())

    def _show_canvas_if_toggled(self, *_args) -> None:
        # A breakpoint hides only the toggle: one setting the Canvas's own
        # visibility would restore, on widening, what it was before narrowing.
        toggle = self.canvas_toggle
        self.canvas.set_visible(toggle.get_visible() and toggle.get_active())

    def show_history(self, view: SidebarView) -> None:
        self.sidebar.show_history(view)

    def clear(self) -> None:
        for view in self.views:
            self.turns.remove(view)
        self.views = []

    def _restyle_colours(self) -> None:
        """What the Skin's stylesheet cannot colour: the picker's tokens and
        the context ring, drawn from the Theme's colours directly."""
        look = self.app.look
        if look is not None and look.theme is not None:
            self.picker.restyle(token_colours(look.theme))
            self.conversation_panel.restyle(ring_colours(look.theme))

    def redraw(self, turn: Turn) -> None:
        """One answer on screen, which refresh skips once it is not the newest."""
        look = self.app.look
        # A view and its turn can differ in number for a moment, while one is added.
        for view, shown in zip(self.views, self.app.conversation.turns, strict=False):
            if shown is turn:
                view.update(turn, look.style, look.scheme)

    def refresh(self, restyle: bool = False) -> None:
        conversation, look = self.app.conversation, self.app.look
        # Settings may have turned it; following is not turning it again.
        with self.allow_everything.handler_block(self._allowing):
            self.allow_everything.set_active(self.app.in_auto_mode)
        if restyle:
            self._restyle_colours()
        fresh = len(self.views)
        while len(self.views) < len(conversation.turns):
            view = TurnView(
                conversation.turns[len(self.views)],
                program_card=self.app.program_card,
                admin_card=self.app.admin_card,
                approval_card=self.app.approval_card,
                form_card=self.app.form_card,
                edit=self.app.ask_to_go_back,
                try_again=lambda turn: self.app.ask_to_go_back(turn, True),
                may_go_back=lambda turn: self.app.conversation.can_go_back(turn),
                may_try_again=lambda turn: self.app.conversation.can_try_again(turn),
                proposal_card=self.app.proposal_card,
            )
            self.views.append(view)
            self.turns.append(view)
        newest = len(self.views) - 1
        for index, (view, turn) in enumerate(
            zip(self.views, conversation.turns, strict=False)
        ):
            if restyle:
                view.restyle(turn, look.style, look.scheme)
            elif index >= min(fresh - 1, newest):
                # Turns added just now are drawn once; after that only the
                # newest can still be changing, and the one before it when a
                # waiting message has just ended it.
                view.update(turn, look.style, look.scheme)
        busy = conversation.busy
        self.send.set_icon_name(
            "media-playback-stop-symbolic" if busy else "go-up-symbolic"
        )
        self.send.set_tooltip_text("Stop" if busy else "Ask")
        self.send_now.set_visible(busy)
        self.title.set_text(conversation.title or UNTITLED)
        self.model_label.set_text(conversation.model_label(self.app.models.default))
        self.footer.set_text(self.app.footer_line())
        self._show_waiting(conversation.waiting)
        self._follow()
        self._update_rail()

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
        self.transcript_clamp.set_margin_start(aside)
        self.composer_clamp.set_margin_start(aside)
        panel.set_visible(shown)

    def _tops(self) -> list[float]:
        """Where each question starts in the scrolled Conversation."""
        # Measured from the content the viewport scrolls, not the viewport,
        # which would give where each is on screen.
        content = self.scroller.get_child().get_child()
        return [
            view.compute_point(content, Graphene.Point())[1].y for view in self.views
        ]

    def _update_rail(self) -> None:
        turns = self.app.conversation.turns
        view = self.scroller.get_vadjustment()
        total, top, height = view.get_upper(), view.get_value(), view.get_page_size()
        # Shown where there is a length to find one's way in: questions to tell
        # apart, more than fits on one screen.
        shown = len(self.views) == len(turns) > 1 and total > height
        self.rail.set_visible(shown)
        if not shown:
            return
        self.rail.show_ticks(ticks(turns, self._tops(), total, top, height))

    def rail_jump(self, index: int) -> None:
        self.scroller.get_vadjustment().set_value(max(self._tops()[index] - 12, 0))

    def _show_waiting(self, waiting) -> None:
        while (row := self.waiting.get_first_child()) is not None:
            self.waiting.remove(row)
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
            for name, act in (
                ("Edit", self._edit_waiting),
                ("Remove", self._remove_waiting),
            ):
                button = Gtk.Button(label=name)
                button.add_css_class("flat")
                button.connect("clicked", lambda _b, m=message.message, a=act: a(m))
                row.append(button)
            self.waiting.append(row)

    def _remove_waiting(self, message: str) -> None:
        self.app.unqueue(message)
        self.refresh()

    def _edit_waiting(self, message: str) -> None:
        self.entry.get_buffer().set_text(self.app.unqueue(message))
        self.refresh()

    def _follow(self) -> None:
        """Keep the newest text in view, unless the reader has scrolled up."""
        adjustment = self.scroller.get_vadjustment()
        near_bottom = (
            adjustment.get_upper() - adjustment.get_page_size() - adjustment.get_value()
        ) < 80
        if near_bottom:
            GLib.idle_add(lambda: adjustment.set_value(adjustment.get_upper()))

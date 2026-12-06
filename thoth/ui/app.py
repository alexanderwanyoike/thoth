#!/usr/bin/env python3
"""Osiris Harness - a drawer on the right edge, opened with Super+A.

The conversation fills the drawer with the newest at the bottom, and the line
to ask in sits below it, as in any chat. The model in play and the tokens
spent are always on show. Escape, Super+A or the panel button close it and
keep the conversation.

Placement and the slide belong to the harness-drawer@osiris Cinnamon
extension: GTK4 on X11 gives an application no way to place its own window.
Without the extension the drawer still works, wherever Muffin puts it.

The app stays resident, like the theme switcher: started at login or by D-Bus
with --gapplication-service, and Super+A runs
`gapplication action dev.osiris.Harness show`.

The conversation logic lives in thoth, where it is tested; this file
holds the application, which passes the person's input to it and its
reports to the window (thoth/ui/drawer.py). The Engine's events arrive on
a thread and are handed to the main loop one at a time.
"""

import os
import threading
from collections.abc import Callable
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from thoth.accounts import Accounts
from thoth.changes import ProgramHistory
from thoth.conversations import AskingChange, Contexts, Conversation
from thoth.engine import ModelRef, PastTurn
from thoth.harness import Harness
from thoth.permissions import (
    INTERFACE_XML,
    OBJECT_PATH,
    Decision,
    Requests,
    SavedRules,
    agent_environment,
)
from thoth.picker import Entry, Reference
from thoth.programs import ProgramCatalog, ProgramChange
from thoth.settings import Models, save_models
from thoth.tools import Servers, SkillDetails, Skills
from thoth.ui.admin_cards import AdminCards
from thoth.ui.asking_presenter import AskingPresenter
from thoth.ui.background import off_main_loop
from thoth.ui.conversation_history import ConversationHistory
from thoth.ui.conversation_side import ConversationSide
from thoth.ui.drawer import Drawer
from thoth.ui.engine_events import EngineEvents
from thoth.ui.engine_link import EngineLink
from thoth.ui.engine_reactions import EngineReactions
from thoth.ui.entry_points import EntryPoints
from thoth.ui.given import Given
from thoth.ui.look import Look
from thoth.ui.permission_cards import PermissionCards
from thoth.ui.picker_offers import PickerOffers
from thoth.ui.placement import Placement
from thoth.ui.program_cards import ProgramCards
from thoth.ui.proposal_cards import ProposalCards
from thoth.ui.question_changes import QuestionChanges
from thoth.ui.settings_data import SettingsData
from thoth.ui.upgrade_restart import UPGRADE_POLL, UpgradeRestart

APP_ID = "dev.osiris.Harness"


class Application(Adw.Application):
    #: Made once GTK has started, before the window.
    look: Look
    # The Engine's ports, which EngineEvents sets on each connect.
    accounts: Accounts
    skills: Skills
    servers: Servers
    contexts: Contexts
    skill_details: SkillDetails
    saved: SavedRules
    requests: Requests
    # Declared here as the window reads it across an import cycle, where
    # mypy cannot infer it from the constructor.
    history: ConversationHistory

    def __init__(self, connection: EngineLink, given: Given):
        super().__init__(application_id=APP_ID)
        self.connection = connection
        self.drawer: Drawer | None = None
        self.conversation = Conversation()
        #: Conversations still being answered while another is on screen,
        #: by session.
        self.backgrounded: dict[str, Conversation] = {}
        self.harness: Harness = given.harness
        self.skill_jobs = given.skill_jobs
        self.connector_jobs = given.connector_jobs
        self.hearing = given.hearing
        self.reports = given.reports
        self.log = given.log
        self.files = given.files
        self.home = given.home
        self.runner = given.runner
        self.models: Models = given.models
        self.unread = given.unread
        self._programs = given.programs
        self._program_history = given.program_history
        # Each job reads the application, or calls back into it, only when it
        # needs to, as the Engine's process and the drawer come later and tests
        # replace them.
        self.admin_cards = AdminCards(given.admin_requests, given.admin_call_of, self)
        self.permission_cards = PermissionCards(given.permission_jobs, self)
        self.program_cards = ProgramCards(
            given.program_jobs,
            programs=lambda: self.programs(),
            background=lambda work, done: self.background(work, done),
            ask=lambda text: self.ask(text),
            parent=lambda: self.window(),
        )
        self.question_changes = QuestionChanges(given.changes, given.going_back, self)
        self.side = ConversationSide(self)
        self.picker_offers = PickerOffers(self)
        self.settings_data = SettingsData(self)
        self.proposal_cards = ProposalCards(
            given.skill_jobs, redraw=lambda: self.refresh()
        )
        self.auto_mode_setting = given.auto_mode_setting
        self.turn_auto_mode = given.turn_auto_mode
        self.permission_jobs = given.permission_jobs
        self.history = ConversationHistory(self, given.history_jobs)
        self.user_css = given.user_css
        self.look_parts = given.look_parts
        self.engine_events = EngineEvents(self)
        self.engine_events.use(given.not_connected)
        self.reactions = EngineReactions(self, lambda: self.program_history())
        self.reports.subscribe(*self.reactions.subscribers())
        self.program_jobs = given.program_jobs
        self.media_settings = given.media_settings
        self.asking = AskingPresenter(
            given.asking_jobs,
            self.background,
            lambda: self.conversation,
            self._failed,
            self._release_conversation,
        )
        given.asking_reports.subscribe(self._asking_changed)
        given.program_reports.subscribe(self._program_changed)
        self.engine_reached = False
        self.problem = "Starting the Engine..."
        self.placement = Placement(lambda: self.drawer, given.extension)
        self.upgrade_restart = UpgradeRestart(self, given.upgrades)
        self.engine_pid: int | None = None
        #: The admin object registered on the bus, or 0 while there is none.
        self._admin_object = 0
        self.entry_points = EntryPoints(self)
        for action in self.entry_points.actions():
            self.add_action(action)

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        # Resident: closing keeps the conversation and the Engine connection.
        self.hold()
        self.look = Look(self.home, self._restyle, self.look_parts)
        # Before the Engine is started, which inherits it, so the agent's sudo
        # asks here.
        os.environ.update(agent_environment(os.environ))
        self.drawer = Drawer(self)
        self.drawer.refresh()
        threading.Thread(target=self._listen, daemon=True).start()
        GLib.timeout_add_seconds(UPGRADE_POLL, self.upgrade_restart.check)

    def do_activate(self) -> None:
        self.toggle()

    def do_dbus_register(
        self, connection: Gio.DBusConnection, object_path: str
    ) -> bool:
        if not Adw.Application.do_dbus_register(self, connection, object_path):
            return False
        interface = Gio.DBusNodeInfo.new_for_xml(INTERFACE_XML).interfaces[0]
        self._admin_object = connection.register_object(
            OBJECT_PATH, interface, self.admin_cards.method_call, None, None
        )
        return True

    def do_dbus_unregister(
        self, connection: Gio.DBusConnection, object_path: str
    ) -> None:
        if self._admin_object:
            connection.unregister_object(self._admin_object)
            self._admin_object = 0
        Adw.Application.do_dbus_unregister(self, connection, object_path)

    def bring_up(self, session: str) -> None:
        """A session's Conversation on screen, with the window open."""
        if session != self.session:
            self.open_past(session)
        if not self.drawer_open:
            self.toggle()

    def toggle(self) -> None:
        if self.drawer is None:
            return
        if self.drawer_open:
            self.close_drawer()
        else:
            self.summon()

    def open_conversation(self, session: str) -> None:
        self.entry_points.open_conversation(session)

    def start_in(self, folder: Path, draft: str | None = None) -> None:
        self.entry_points.start_in(folder, draft)

    def start_waiting(self) -> bool:
        return self.entry_points.start_waiting()

    @property
    def drawer_open(self) -> bool:
        return self.placement.open

    def summon(self) -> None:
        self.placement.summon()
        if self.session in self.unread_sessions:
            self._mark_read(self.session)
            self.load_history()

    def close_drawer(self) -> None:
        self.placement.close()

    def expand(self, expanded: bool) -> None:
        self.placement.expand(expanded)

    def footer_line(self) -> str:
        if not self.engine_reached:
            return self.problem
        spent = self.conversation.tokens_spent
        return f"{spent:,} tokens  ·  allowance not reported"

    def background[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        off_main_loop(work, done, self._failed)

    def _failed(self, error: Exception) -> None:
        self.problem = str(error)
        GLib.idle_add(self.refresh)

    def open_page(self, url: str) -> None:
        Gtk.UriLauncher.new(url).launch(self.window(), None, None, None)

    def choose_model(self, model: ModelRef) -> None:
        self.models = Models(default=model, fallback=self.models.fallback)
        save_models(self.files, self.home, self.models)
        session = self.session
        self.background(lambda: self.harness.use_model(session, model), lambda _r: None)

    def programs(self) -> ProgramCatalog:
        return self._programs

    def program_history(self) -> ProgramHistory:
        return self._program_history

    def _program_changed(self, _change: ProgramChange) -> None:
        self.window().refresh(restyle=True)

    @property
    def session(self) -> str | None:
        return self.conversation.session

    @property
    def directory(self) -> Path:
        session = self.session
        folder = self.harness.known_folder(session) if session is not None else None
        return folder or self.conversation.folder or self.home

    @property
    def unread_sessions(self) -> frozenset[str]:
        return self.unread.sessions()

    def load_history(self) -> None:
        self.history.load()

    def offered(self, sign: str) -> list[Entry]:
        return self.picker_offers.offered(sign)

    def refresh_offers(self) -> None:
        self.picker_offers.refresh()

    def update_panel(self) -> None:
        self.side.update_panel()

    def update_canvas(self) -> None:
        self.side.update_canvas()

    def open_past(self, session: str) -> None:
        self.history.open_past(session)

    def restore_waiting(self, session: str) -> None:
        self.history.restore_waiting(session)

    @property
    def in_auto_mode(self) -> bool:
        return self.auto_mode_setting.auto_mode()

    def set_auto_mode(self, on: bool) -> None:
        self.turn_auto_mode.keep(on=on)
        self.window().refresh()
        self.background(self.turn_auto_mode.free, self._freed)
        self.background(self.turn_auto_mode.restart, lambda _r: None)

    def _freed(self, decisions: list[Decision]) -> None:
        for decision in decisions:
            self.reports.deliver(decision)

    def window(self) -> Drawer:
        """The window, which exists once the application has started."""
        if self.drawer is None:
            raise RuntimeError("the window is drawn only once Thoth has started")
        return self.drawer

    def back_to(self, session: str, past: list[PastTurn]) -> None:
        """The Conversation as it was before a question it went back from."""
        self.conversation = self.history.restored(session, past)
        self.window().clear()
        self.update_canvas()

    def new_conversation(self, folder: Path | None = None) -> bool:
        """A new Conversation, in ``folder``'s Project or in none; False if the
        one on screen cannot be left yet."""
        if not self.leave():
            return False
        self.conversation = Conversation(folder=folder)
        window = self.window()
        window.clear()
        window.refresh()
        window.entry.grab_focus()
        self.load_history()
        self.update_canvas()
        return True

    def leave(self) -> bool:
        """Keep the Conversation on screen while Osiris still works on it;
        False while its first question is on the way, as it has no session
        to be kept by until the Engine opens one."""
        conversation, session = self.conversation, self.session
        if session is None:
            return not (conversation.busy or self.asking.waiting(conversation))
        if conversation.busy or self.asking.working(conversation):
            self.backgrounded[session] = conversation
        return True

    def _release_conversation(self, conversation: Conversation) -> None:
        session = conversation.session
        if session is not None and self.backgrounded.get(session) is conversation:
            del self.backgrounded[session]

    def ask(self, text: str, references: tuple[Reference, ...] = ()) -> None:
        self.asking.ask(text, references)
        self.window().refresh()

    def send_now(self, text: str, references: tuple[Reference, ...] = ()) -> None:
        self.asking.send_now(text, references)

    def unqueue(self, message: str) -> str:
        """Take a waiting message back from the Engine; its text."""
        return self.asking.take_back(message)

    def stop(self) -> None:
        self.asking.stop()

    def _asking_changed(self, change: AskingChange) -> None:
        if self.asking.shown(change):
            self.load_history()
            self.start_waiting()
        self.refresh()

    def _listen(self) -> None:
        """Pass the Engine's events to the main loop, for good."""
        self.connection.run(self.engine_events)

    def conversation_of(self, session: str) -> Conversation | None:
        """The Conversation an event is for: one kept working off screen, the
        one on screen, or none."""
        if session in self.backgrounded:
            return self.backgrounded[session]
        return self.conversation if session == self.session else None

    def _mark_read(self, session: str) -> None:
        self.unread.read(session)
        self.withdraw_notification(session)

    def refresh(self) -> bool:
        self.window().refresh()
        return False

    def _restyle(self) -> None:
        if self.drawer is not None:
            self.drawer.refresh(restyle=True)
            self.drawer.canvas.restyle(self.look.scheme, self.look.theme)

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

import threading
from collections.abc import Callable
from pathlib import Path

from gi.repository import Adw, GLib, Gtk

from thoth.conversations import AskingChange, Conversation, Opened
from thoth.desktop import WINDOW_BUS
from thoth.engine import Attachment, ModelRef, Question
from thoth.loop_work import LoopWork
from thoth.picker import Entry
from thoth.programs import ProgramChange
from thoth.settings import Models
from thoth.ui.admin_cards import AdminCards
from thoth.ui.asking_presenter import AskingPresenter
from thoth.ui.conversation_history import ConversationHistory
from thoth.ui.conversation_screen import ConversationScreen
from thoth.ui.conversation_side import ConversationSide
from thoth.ui.drawer import Drawer
from thoth.ui.engine_events import EngineEvents
from thoth.ui.engine_reactions import EngineReactions
from thoth.ui.entry_points import EntryPoints
from thoth.ui.given import Given
from thoth.ui.look import Look
from thoth.ui.model_choices import ModelChoices
from thoth.ui.ordered_actions import OrderedActions
from thoth.ui.permission_cards import PermissionCards
from thoth.ui.picker_offers import PickerOffers
from thoth.ui.placement import Placement
from thoth.ui.program_cards import ProgramCards
from thoth.ui.proposal_cards import ProposalCards
from thoth.ui.question_changes import QuestionChanges
from thoth.ui.settings_data import SettingsData
from thoth.ui.upgrade_restart import UPGRADE_POLL, UpgradeRestart
from thoth.way_in import (
    AccountsClient,
    ConnectorsClient,
    EngineState,
    MediaClient,
    SkillsClient,
    WorkspaceClient,
)

APP_ID = WINDOW_BUS


class Application(Adw.Application):
    #: Made once GTK has started, before the window.
    look: Look
    # Declared here as the window reads it across an import cycle, where
    # mypy cannot infer it from the constructor.
    history: ConversationHistory

    def __init__(self, given: Given):
        super().__init__(application_id=APP_ID)
        self.drawer: Drawer | None = None
        self._work = LoopWork(lambda error: self._failed(error))
        self.client = given.client
        self.model_choices = ModelChoices(
            self.client.accounts,
            lambda work, done: self.background(work, done),
            lambda: self.refresh(),
            lambda error: self._failed(error),
        )
        self.auto_mode_choices = OrderedActions(
            lambda work, done: self.background(work, done),
            lambda: self.refresh(),
            lambda error: self._failed(error),
        )
        self.screen = ConversationScreen(
            self.client.screen, self._show_presence, self.client.conversation
        )
        self.home = given.home
        self.launcher = given.launcher
        # Each job reads the application, or calls back into it, only when it
        # needs to, as the Engine's process and the drawer come later and tests
        # replace them.
        self.admin_cards = AdminCards(self, self.client.cards)
        self.permission_cards = PermissionCards(self.client.cards, self)
        self.program_cards = ProgramCards(
            self.client.programs,
            host=self,
            background=lambda work, done: self.background(work, done),
            ask=lambda text: self.ask(Question(text)),
        )
        self.question_changes = QuestionChanges(self.client.programs, self.client, self)
        self.side = ConversationSide(self)
        self.picker_offers = PickerOffers(self)
        self.settings_data = SettingsData(self)
        self.proposal_cards = ProposalCards(
            self.client.skills, redraw=lambda: self.refresh()
        )
        self.folds = given.folds
        self.history = ConversationHistory(self, self.client)
        self.user_css = given.user_css
        self.look_parts = given.look_parts
        self.engine_events = EngineEvents(self)
        self.client.engine.subscribe(
            self._transport_changed, self.engine_events.changed
        )
        self.reactions = EngineReactions(self)
        self.client.subscribe_changes(
            *self.reactions.subscribers(), self.admin_cards.changed
        )
        self.asking = AskingPresenter(
            self.client,
            self.background,
            lambda: self.conversation,
            self._failed,
        )
        self.client.subscribe_asking(self._asking_changed)
        self.client.programs.subscribe(self._program_changed)
        self._problem: str | None = None
        self._card_problem: tuple[str | None, str] | None = None
        self._card_problem_timer = 0
        self.placement = Placement(
            lambda: self.drawer, given.extension, self.screen.visible
        )
        self.upgrade_restart = UpgradeRestart(self, given.upgrades)
        self.entry_points = EntryPoints(self)
        for action in self.entry_points.actions():
            self.add_action(action)

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        # Resident: closing keeps the conversation and the Engine connection.
        self.hold()
        self.look = Look(self.home, self._restyle, self.look_parts)
        self.drawer = Drawer(self)
        self.drawer.refresh()
        threading.Thread(target=self._listen, daemon=True).start()
        GLib.timeout_add_seconds(UPGRADE_POLL, self.upgrade_restart.check)

    def do_activate(self) -> None:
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

    def _show_presence(self, session: str | None, visible: bool) -> None:
        if self.client.screen.show(session, visible=visible):
            self.load_history()

    def close_drawer(self) -> None:
        self.placement.close()

    def expand(self, expanded: bool) -> None:
        self.placement.expand(expanded)

    def _transport_changed(self, state: EngineState) -> None:
        if not state.service_reached:
            self.admin_cards.clear()

    @property
    def service_reached(self) -> bool:
        return self.client.engine.state().service_reached

    @property
    def engine_reached(self) -> bool:
        return self.client.engine.state().connected

    @property
    def engine_pid(self) -> int | None:
        return self.client.engine.state().pid

    @property
    def problem(self) -> str:
        state = self.client.engine.state()
        if not state.connected and not state.starting:
            return state.problem
        return self._problem or state.problem

    @problem.setter
    def problem(self, message: str) -> None:
        self._problem = message

    def clear_problem(self) -> None:
        self._problem = None
        self._dismiss_card_problem()

    def _dismiss_card_problem(self) -> None:
        self._card_problem = None
        if self._card_problem_timer:
            GLib.source_remove(self._card_problem_timer)
            self._card_problem_timer = 0

    def _expire_card_problem(self) -> bool:
        self._card_problem_timer = 0
        self._card_problem = None
        if self.drawer is not None:
            self.refresh()
        return False

    def show_card_problem(self, session: str | None, message: str) -> None:
        self._dismiss_card_problem()
        self._card_problem = (session, message)
        self.refresh()
        self._card_problem_timer = GLib.timeout_add_seconds(
            5, self._expire_card_problem
        )

    def footer_line(self) -> str:
        if not self.engine_reached:
            return self.problem
        spent = self.conversation.tokens_spent
        usage = f"{spent:,} tokens  ·  allowance not reported"
        if self._card_problem is not None and self._card_problem[0] == self.session:
            return f"{self._card_problem[1]}  ·  {usage}"
        return usage

    @property
    def local_work_pending(self) -> bool:
        return self._work.busy()

    def background[T](self, work: Callable[[], T], done: Callable[[T], None]) -> None:
        self._work.run(work, done)

    def _failed(self, error: Exception) -> None:
        self.problem = str(error)
        GLib.idle_add(self.refresh)

    def open_page(self, url: str) -> None:
        Gtk.UriLauncher.new(url).launch(self.window(), None, None, None)

    @property
    def accounts(self) -> AccountsClient:
        return self.client.accounts

    @property
    def models(self) -> Models:
        return self.client.accounts.settings()

    @property
    def media_settings(self) -> MediaClient:
        return self.client.accounts.media

    def choose_model(self, model: ModelRef) -> None:
        conversation = self.conversation
        self.model_choices.choose(
            self.session, model, lambda: conversation.chose(model)
        )

    def keep_attachment(self, source: Path, name: str) -> Attachment:
        return self.client.attachments.keep(source, name)

    def programs(self) -> WorkspaceClient:
        return self.client.workspace

    def _program_changed(self, _change: ProgramChange) -> None:
        self.window().refresh(restyle=True)

    @property
    def conversation(self) -> Conversation:
        return self.screen.current

    @conversation.setter
    def conversation(self, conversation: Conversation) -> None:
        self.screen.show(conversation)

    @property
    def backgrounded(self) -> dict[str, Conversation]:
        return self.screen.off_screen(self.asking.working)

    @property
    def session(self) -> str | None:
        return self.conversation.session

    @property
    def directory(self) -> Path:
        return self.client.workspace.location(
            self.session, self.conversation.folder
        ).folder

    @property
    def unread_sessions(self) -> frozenset[str]:
        return self.client.screen.unread()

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

    @property
    def skill_jobs(self) -> SkillsClient:
        return self.client.skills

    @property
    def connector_jobs(self) -> ConnectorsClient:
        return self.client.connectors

    @property
    def in_auto_mode(self) -> bool:
        return self.client.auto_mode.enabled()

    def set_auto_mode(self, on: bool) -> None:
        if self.service_reached:
            self.auto_mode_choices.submit(lambda: self.client.auto_mode.set(on=on))

    def window(self) -> Drawer:
        """The window, which exists once the application has started."""
        if self.drawer is None:
            raise RuntimeError("the window is drawn only once Thoth has started")
        return self.drawer

    def back_to(self, session: str) -> None:
        """Draw the Conversation as it was before a question it went back from."""
        restored = self.client.conversation(session)
        if restored is not None:
            self.conversation = restored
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
        conversation = self.conversation
        return self.session is not None or not (
            conversation.busy or self.asking.waiting(conversation)
        )

    def ask(self, question: Question) -> None:
        self.asking.ask(question)
        self.window().refresh()

    def send_now(self, question: Question) -> None:
        self.asking.send_now(question)

    def unqueue(self, message: str) -> str:
        """Take a waiting message back from the Engine; its text."""
        return self.asking.take_back(message)

    def stop(self) -> None:
        self.asking.stop()

    def _asking_changed(self, change: AskingChange) -> None:
        if isinstance(change, Opened):
            self.screen.opened(change)
        if self.asking.shown(change):
            self.load_history()
            self.start_waiting()
        self.refresh()

    def _listen(self) -> None:
        """Pass the Engine's events to the main loop, for good."""
        self.client.engine.start()

    def conversation_of(self, session: str) -> Conversation | None:
        return self.client.conversation(session) or (
            self.conversation if self.session == session else None
        )

    def refresh(self) -> bool:
        self.window().refresh()
        return False

    def _restyle(self) -> None:
        if self.drawer is not None:
            self.drawer.refresh(restyle=True)
            self.drawer.canvas.restyle(self.look.scheme, self.look.theme)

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
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk
from osiris.platform import (
    HttpError,
)
from osiris.programs.programs import ProgramError, Programs

from thoth.accounts import Accounts
from thoth.changes import credit_shell_commits
from thoth.connectors import (
    State as ConnectorState,
)
from thoth.context import slices
from thoth.conversations import (
    AskingChange,
    Change,
    Contexts,
    Conversation,
    HistoryRead,
    Turn,
    becomes_unread,
)
from thoth.engine import (
    Action,
    Event,
    Failed,
    Finished,
    FormAnswer,
    FormAsked,
    ModelRef,
    Stopped,
    ToolCalled,
    ToolFinished,
)
from thoth.harness import Harness
from thoth.history import (
    CODE_DIR,
    project_program,
)
from thoth.notice import notice_of
from thoth.permissions import (
    HARNESS_GIVES_UP,
    INTERFACE_XML,
    OBJECT_PATH,
    REFUSED,
    AdminCall,
    AdminRequest,
    Answer,
    Asking,
    Decision,
    Requests,
    SavedRules,
    Show,
    agent_environment,
)
from thoth.picker import Entry, Reference, project_files
from thoth.programs import ChangesRead, ProgramChange, WentBack
from thoth.proposals import Proposal
from thoth.review import comment
from thoth.saved_rules import SavedRule
from thoth.settings import Models, save_models
from thoth.skill_rules import SkillInfo
from thoth.status import Status, status_of
from thoth.titles import title_of
from thoth.tools import Servers, SkillDetails, Skills
from thoth.ui.admin_card import AdminCard
from thoth.ui.admin_presenter import admin_view
from thoth.ui.approval_card import ApprovalCard
from thoth.ui.approval_presenter import approval_view
from thoth.ui.asking_presenter import AskingPresenter
from thoth.ui.changes_presenter import (
    changes_note,
    going_back_view,
    questions_dropped,
    went_back_note,
)
from thoth.ui.deleting import deleting_dialog
from thoth.ui.drawer import Drawer
from thoth.ui.engine_link import Connection, EngineLink
from thoth.ui.form_card import FormCard
from thoth.ui.given import Given
from thoth.ui.going_back import going_back_dialog
from thoth.ui.history_presenter import deleting_view, sidebar_view
from thoth.ui.look import Look
from thoth.ui.placement import Placement
from thoth.ui.program_card import ProgramCard
from thoth.ui.program_card_view import card_view
from thoth.ui.program_history import ProgramHistory
from thoth.ui.proposal_card import ProposalCard
from thoth.where import branch, project_name

APP_ID = "dev.osiris.Harness"
#: Seconds between looks at whether Osiris or Thoth was upgraded under the window.
UPGRADE_POLL = 10


@dataclass
class AdminShown:
    """An admin password card on screen: what it asks, the card and the timer
    that lets it lapse."""

    request: AdminRequest
    card: AdminCard
    lapse: int


class Application(Adw.Application):
    def __init__(self, connection: EngineLink, given: Given):
        super().__init__(application_id=APP_ID)
        self.connection = connection
        self.drawer: Drawer | None = None
        self.conversation = Conversation()
        #: Conversations still being answered while another is on screen,
        #: by session.
        self.backgrounded: dict[str, Conversation] = {}
        self.harness: Harness = given.harness
        self.changes = given.changes
        self.going_back = given.going_back
        self.skill_jobs = given.skill_jobs
        self.connector_jobs = given.connector_jobs
        self.hearing = given.hearing
        self.reports = given.reports
        self.log = given.log
        #: The past Conversations the sidebar shows, newest first.
        self.pasts: list = []
        self.look: Look | None = None
        #: What the message box's picker lists, by the sign that opens it.
        self.offers: dict[str, list[Entry]] = {}
        self.files = given.files
        self.home = given.home
        self.runner = given.runner
        self.models: Models = given.models
        self.unread = given.unread
        self.admin_requests = given.admin_requests
        self.admin_call_of = given.admin_call_of
        self.auto_mode_setting = given.auto_mode_setting
        self.turn_auto_mode = given.turn_auto_mode
        self.permission_jobs = given.permission_jobs
        self.history_jobs = given.history_jobs
        self.user_css = given.user_css
        self._use(given.not_connected)
        self.reports.subscribe(*self._subscribers())
        self.program_jobs = given.program_jobs
        self.media_settings = given.media_settings
        self.asking = AskingPresenter(
            given.asking_jobs,
            lambda work: self.background(work, lambda _result: None),
            lambda: self.conversation,
        )
        given.asking_reports.subscribe(self._asking_changed)
        given.program_reports.subscribe(self._program_changed)
        #: Whether the Engine has connected once; until then the footer says
        #: what holds it up.
        self.engine_reached = False
        self.problem = "Starting the Engine..."
        self.placement = Placement(lambda: self.drawer, given.extension)
        self.upgrades = given.upgrades
        #: The Engine's process, which the agent's commands descend from.
        self.engine_pid: int | None = None
        #: The admin password cards on screen and their lapse timers, by session.
        self.admin_cards: dict[str, AdminShown] = {}
        #: Each approval card waiting for the person, by session and request.
        self.approvals: dict[tuple[str, str], ApprovalCard] = {}
        #: Each form card waiting for the person, by form.
        self.forms: dict[str, FormCard] = {}
        self._admin_object = 0
        #: An Entry point's folder and draft, until it can be started.
        self.waiting: tuple[Path, str | None] | None = None
        show = Gio.SimpleAction.new("show", None)
        show.connect("activate", lambda *_: self.toggle())
        self.add_action(show)
        opening = Gio.SimpleAction.new("open-conversation", GLib.VariantType.new("s"))
        opening.connect(
            "activate",
            lambda _action, session: self.open_conversation(session.get_string()),
        )
        self.add_action(opening)
        starting = Gio.SimpleAction.new(
            "new-conversation-in", GLib.VariantType.new("s")
        )
        starting.connect(
            "activate", lambda _action, folder: self.start_in(Path(folder.get_string()))
        )
        self.add_action(starting)
        drafting = Gio.SimpleAction.new(
            "new-conversation-in-with", GLib.VariantType.new("(ss)")
        )
        drafting.connect(
            "activate", lambda _action, given: self.start_in(Path(given[0]), given[1])
        )
        self.add_action(drafting)

    def do_startup(self):
        Adw.Application.do_startup(self)
        # Resident: closing keeps the conversation and the Engine connection.
        self.hold()
        self.look = Look(self.home, self._restyle)
        # Before the Engine is started, which inherits it, so the agent's sudo
        # asks here.
        os.environ.update(agent_environment(os.environ))
        self.drawer = Drawer(self)
        self.drawer.refresh()
        threading.Thread(target=self._listen, daemon=True).start()
        GLib.timeout_add_seconds(UPGRADE_POLL, self._restart_if_upgraded)

    def _restart_if_upgraded(self) -> bool:
        """Quit once Osiris or Thoth is upgraded under it and nothing is under
        way; D-Bus starts the new code on the next Super+A."""
        in_use = (
            self.open
            or self.conversation.busy
            or bool(self.backgrounded)
            or self.program_jobs.any_busy()
        )
        if not any(each.restart_due(in_use=in_use) for each in self.upgrades):
            return GLib.SOURCE_CONTINUE
        self.quit()
        return GLib.SOURCE_REMOVE

    def do_activate(self):
        self.toggle()

    def do_dbus_register(self, connection, object_path):
        if not Adw.Application.do_dbus_register(self, connection, object_path):
            return False
        interface = Gio.DBusNodeInfo.new_for_xml(INTERFACE_XML).interfaces[0]
        self._admin_object = connection.register_object(
            OBJECT_PATH, interface, self._admin_call, None, None
        )
        return True

    def do_dbus_unregister(self, connection, object_path):
        if self._admin_object:
            connection.unregister_object(self._admin_object)
            self._admin_object = 0
        Adw.Application.do_dbus_unregister(self, connection, object_path)

    def _admin_call(
        self, connection, sender, _path, _interface, _method, parameters, invocation
    ) -> None:
        """The helper asks; who it is comes from the bus, never from what it
        says about itself."""
        command, _prompt = parameters.unpack()

        call = self.admin_call_of(invocation)

        def identified(bus, result) -> None:
            try:
                (pid,) = bus.call_finish(result).unpack()
            except GLib.Error:
                call.refuse(REFUSED, "the caller is unknown")
                return
            self.admin_asked(pid, command, call)

        connection.call(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "GetConnectionUnixProcessID",
            GLib.Variant("(s)", (sender,)),
            GLib.VariantType("(u)"),
            Gio.DBusCallFlags.NONE,
            -1,
            None,
            identified,
        )

    def admin_asked(self, caller: int, command: list[str], call: AdminCall) -> None:
        shown = self.admin_requests.ask(
            caller,
            command,
            call,
            engine=self.engine_pid,
            known=lambda session: self._conversation_of(session) is not None,
        )
        conversation = None if shown is None else self._conversation_of(shown.session)
        if shown is not None and conversation is not None:
            self._show_admin_card(shown, conversation)

    def _show_admin_card(self, shown: Show, conversation: Conversation) -> None:
        session, request = shown.session, shown.request
        card = AdminCard(
            admin_view(request),
            on_allow=lambda password: self.admin_answer(session, password),
            on_deny=lambda: self.admin_answer(session, None),
        )
        lapse = GLib.timeout_add_seconds(
            HARNESS_GIVES_UP, lambda: self.admin_answer(session, None) or False
        )
        self.admin_cards[session] = AdminShown(request, card, lapse)
        conversation.needs_password(request)
        if session != self.session:
            self.open_past(session)
        if not self.open:
            self.toggle()
        self.drawer.refresh()
        card.entry.grab_focus()

    def admin_card(self, request: AdminRequest) -> Gtk.Widget:
        """The card for a waiting request, the same one each time it is drawn,
        so what is typed in it survives a redraw."""
        for shown in self.admin_cards.values():
            if shown.request is request:
                return shown.card
        return Gtk.Box()

    def approval_card(self, turn: Turn) -> Gtk.Widget:
        """The card for a held action, the same one each time it is drawn, so
        what is typed in it survives a redraw."""
        asking, held = turn.asking, turn.held
        if asking is None or held is None:
            return Gtk.Box()
        key = (asking.session, asking.request)
        if key not in self.approvals:
            self.approvals[key] = ApprovalCard(
                approval_view(held),
                on_answer=lambda answer, reply: self.answer_card(asking, answer, reply),
            )
        return self.approvals[key]

    def answer_card(self, asking: Asking, answer: Answer, reply: str) -> None:
        """The Engine is answered off the main loop; the decision comes back
        to the Conversation like any other."""
        self.approvals.pop((asking.session, asking.request), None)
        approval = self.permission_jobs.approval

        def answered(decision: Decision | None) -> None:
            if decision is not None:
                self.reports.deliver(decision)
            self.load_history()

        self.background(lambda: approval.answer(asking, answer, reply), answered)

    def form_card(self, turn: Turn) -> Gtk.Widget:
        """The card for what the model asks the person, the same one each time
        it is drawn, so what is typed in it survives a redraw."""
        form = turn.form
        if form is None:
            return Gtk.Box()
        if form.form not in self.forms:
            self.forms[form.form] = FormCard(
                form, on_answer=lambda answers: self.answer_form(form, answers)
            )
        return self.forms[form.form]

    def answer_form(self, form: FormAsked, answers: dict[str, FormAnswer]) -> None:
        """The card goes at once and the Engine is answered off the main loop;
        an answer it refuses brings the same card back, as it was left."""
        conversation = self._conversation_of(form.session)
        if conversation is not None:
            conversation.form_answered()
            self.drawer.refresh()
        form_answer = self.permission_jobs.form

        def sent(why: str | None) -> None:
            if why is None:
                self.forms.pop(form.form, None)
            elif conversation is not None:
                conversation.form_refused(form, why)
                self.drawer.refresh()
            self.load_history()

        self.background(lambda: form_answer.answer(form, answers), sent)

    def admin_answer(self, session: str, password: str | None) -> None:
        shown = self.admin_cards.pop(session, None)
        if shown is not None:
            GLib.source_remove(shown.lapse)
        if not self.admin_requests.answer(session, password):
            return
        conversation = self._conversation_of(session)
        if conversation is not None:
            conversation.password_answered()
        self.drawer.refresh()

    def toggle(self) -> None:
        if self.drawer is None:
            return
        if self.open:
            self.close_drawer()
        else:
            self.summon()

    def open_conversation(self, session: str) -> None:
        """What a notification opens when clicked: the drawer, on its
        Conversation."""
        if not self.open:
            self.summon()
        self.open_past(session)

    def start_in(self, folder: Path, draft: str | None = None) -> None:
        """An Entry point: the drawer, on a new Conversation in folder's Project,
        with a request written in the input but not sent."""
        if not (folder.is_absolute() and folder.is_dir()):
            return
        if not self.open:
            self.summon()
        self.waiting = (folder, draft)
        self.start_waiting()

    def start_waiting(self) -> bool:
        """Start the Entry point given, once the Conversation on screen can be
        left."""
        if self.waiting is None:
            return False
        folder, draft = self.waiting
        if not self.new_conversation(folder):
            return False
        self.waiting = None
        if draft:
            self.drawer.draft(draft)
        return False

    @property
    def open(self) -> bool:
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

    def background(self, work, done) -> None:
        """Run work off the main loop and hand its result back to it."""

        def run():
            try:
                result = work()
            except Exception as error:  # Any error is shown in the drawer.
                self.problem = str(error)
                GLib.idle_add(self._refresh)
                return
            GLib.idle_add(lambda: done(result) or False)

        threading.Thread(target=run, daemon=True).start()

    def open_page(self, url: str) -> None:
        Gtk.UriLauncher.new(url).launch(self.drawer, None, None, None)

    def choose_model(self, model: ModelRef) -> None:
        self.models = Models(default=model, fallback=self.models.fallback)
        save_models(self.files, self.home, self.models)
        self.background(lambda: self.harness.use_model(model), lambda _r: None)

    def programs(self) -> Programs:
        return Programs(self.files, self.runner, self.home)

    def program_card(self, name: str) -> Gtk.Widget:
        found = [p for p in self.programs().programs() if p.manifest.name == name]
        if not found:
            gone = Gtk.Label(label=f"{name} is no longer in ~/Code", xalign=0)
            gone.add_css_class("harness-meta")
            return gone
        return ProgramCard(
            found[0],
            card_view(found[0].state, self.program_jobs.state(name)),
            on_try=self.try_program,
            on_install=self.install_program,
            on_fix=self.fix_program,
        )

    def try_program(self, name: str) -> None:
        jobs = self.program_jobs
        self.background(lambda: jobs.try_program(name), lambda _result: None)

    def install_program(self, name: str) -> None:
        label = self.programs().manifest(name).label
        dialog = Adw.AlertDialog(
            heading=f"Install {label}?",
            body=(
                f"{label} will be in the applications menu and the launcher, "
                "and can be kept in the dock.\n\nPrograms are not confined yet: "
                "it runs as you, with everything you can reach."
            ),
        )
        dialog.add_response("cancel", "Cancel")
        dialog.add_response("install", "Install")
        dialog.set_response_appearance("install", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_close_response("cancel")

        def chosen(_dialog, response: str) -> None:
            if response == "install":
                jobs = self.program_jobs
                self.background(lambda: jobs.install(name), lambda _result: None)

        dialog.connect("response", chosen)
        dialog.present(self.drawer)

    def fix_program(self, name: str) -> None:
        label = self.programs().manifest(name).label
        request = self.program_jobs.fix(name, label)
        if request is not None:
            self.ask(request)

    def _program_changed(self, _change: ProgramChange) -> None:
        self.drawer.refresh(restyle=True)

    @property
    def session(self) -> str | None:
        return self.harness.session

    @property
    def running(self) -> frozenset[str]:
        return self.harness.running

    @property
    def unread_sessions(self) -> frozenset[str]:
        return self.unread.sessions()

    @property
    def statuses(self) -> dict[str, Status]:
        """How each Conversation stands, for the sidebar."""
        unread = self.unread_sessions
        open_now = [(self.session, self.conversation), *self.backgrounded.items()]
        waiting = {s for s, c in open_now if s is not None and c.waits_for_person}
        found = {
            session: status_of(
                session, running=self.running, waiting=waiting, unread=unread
            )
            for session in self.running | unread | waiting
        }
        return {session: status for session, status in found.items() if status}

    def load_history(self) -> None:
        load = self.history_jobs.load

        def show(read: HistoryRead) -> None:
            self.pasts = read.pasts
            self.drawer.show_history(
                sidebar_view(
                    read.pasts, self.home, current=self.session, statuses=self.statuses
                )
            )
            if self.session in read.moved:
                self.update_panel()

        self.background(load.load, show)

    def proposal_card(self, proposal: Proposal) -> Gtk.Widget:
        decided = self.skill_jobs.decided(proposal.name)
        return ProposalCard(
            proposal, decided, on_keep=self.keep_skill, on_decline=self.decline_skill
        )

    def keep_skill(self, proposal: Proposal) -> None:
        self.skill_jobs.keep(proposal)
        self._refresh()

    def decline_skill(self, proposal: Proposal) -> None:
        self.skill_jobs.decline(proposal)
        self._refresh()

    def read_saved_rules(self) -> list[SavedRule]:
        return self.permission_jobs.saved_rules.rules(self.saved)

    def remove_saved_rule(self, rule: SavedRule) -> None:
        self.permission_jobs.saved_rules.remove(self.saved, rule)

    def read_skills(self) -> list[SkillInfo]:
        """The skills a session where the Conversation runs can load."""
        return self.skill_jobs.skills(self.skill_details, self.harness.directory)

    def skill_origin(self, path: str) -> str:
        return self.skill_jobs.origin(path, self.harness.directory)

    def connector_states(self) -> dict[str, ConnectorState]:
        """As the Engine finds each server for the Conversation on screen."""
        return self.connector_jobs.states(self.servers, self.harness.directory)

    def offered(self, sign: str) -> list[Entry]:
        return self.offers.get(sign, [])

    def refresh_offers(self) -> None:
        """Gather what the picker lists for where the Conversation runs: the
        Project's files, and the skills a session there can load."""
        directory = self.harness.directory
        here = project_program(directory, self.home)
        programs, skills, servers = self.programs(), self.skills, self.servers
        skill_jobs, connector_jobs = self.skill_jobs, self.connector_jobs

        def gather() -> dict[str, list[Entry]]:
            try:
                files = programs.files(here) if here else []
            except ProgramError:
                # A folder in ~/Code the person made themselves.
                files = []
            return {
                "@": project_files(directory, files)
                + connector_jobs.offered(servers, directory),
                "/": skill_jobs.offered(skills, directory),
            }

        def found(offers: dict[str, list[Entry]]) -> None:
            if self.harness.directory == directory:
                self.offers = offers
                self.drawer.picker.refresh()

        self.background(gather, found)

    def update_panel(self) -> None:
        """Fill the Conversation panel: what is known at once now, what needs
        the Engine or git when it comes back."""
        if self.drawer is None:
            return
        panel, conversation = self.drawer.conversation_panel, self.conversation
        directory, session = self.harness.directory, self.session
        project = project_name(directory, self.home)
        model = conversation.model or self.models.default
        turns = conversation.turns
        panel.show_where(project, "")
        panel.show_changes(
            [
                (at, title_of(turn.question), len(turn.commits))
                for at, turn in enumerate(turns)
                if turn.commits
            ],
            lambda at: self.show_changes(turns[at]),
        )
        servers, contexts, accounts = self.servers, self.contexts, self.accounts
        connector_jobs = self.connector_jobs

        def gather():
            states = connector_jobs.states(servers, directory)
            use = contexts.context_use(session) if session else None
            window = (
                next((m.context for m in accounts.models() if m.ref == model), 0)
                if model and use
                else 0
            )
            return (
                branch(self.runner, directory),
                states,
                use,
                window,
            )

        def found(gathered) -> None:
            if self.session != session:
                # Another Conversation came on screen meanwhile, such as one
                # reopening: fill the panel for that one instead.
                self.update_panel()
                return
            checked_out, states, use, window = gathered
            panel.show_where(project, checked_out)
            panel.show_connectors(states)
            if use is not None and window:
                panel.show_context(
                    slices(use.sizes, use.used, window), use.used, window
                )
            else:
                panel.show_no_context()

        self.background(gather, found)

    def update_canvas(self) -> None:
        # The panel follows the Conversation while it is on screen.
        if self.drawer is not None and self.drawer.conversation_panel.get_mapped():
            self.update_panel()
        # The picker lists what is where the Conversation runs, which changes
        # whenever its Canvas does.
        self.refresh_offers()
        # What this run changed, and what the Conversation changed before, as
        # the log has it: a reopened Conversation brings its Canvas back.
        earlier = self.log.programs_of(self.session) if self.session else []
        # A Conversation in a Program's Project is about that Program first.
        here = project_program(self.harness.directory, self.home)
        names = list(
            dict.fromkeys(
                [*([here] if here else []), *earlier, *self.conversation.programs]
            )
        )
        programs = self.programs()

        def gather():
            known = {p.manifest.name: p for p in programs.programs()}
            return [
                (known[name], programs.files(name)) for name in names if name in known
            ]

        # Gathered off the main loop: by the time it is back another
        # Conversation may be on screen, and its Canvas is not this one.
        session = self.session

        def show(found) -> None:
            if self.session == session:
                self.drawer.show_canvas(found, session)

        self.background(gather, show)

    def archive(self, session: str) -> None:
        archive = self.history_jobs.archive

        def archived(_result: None) -> None:
            self.withdraw_notification(session)
            self.load_history()

        self.background(lambda: archive.archive(session), archived)

    def ask_to_delete(self, session: str, title: str) -> None:
        dialog = deleting_dialog(deleting_view(title))

        def chosen(_dialog, response: str) -> None:
            if response != "delete":
                return
            delete, on_screen = self.history_jobs.delete, session == self.session
            self.background(
                lambda: delete.delete(session),
                lambda _r: self._deleted(session, on_screen=on_screen),
            )

        dialog.connect("response", chosen)
        dialog.present(self.drawer)

    def _deleted(self, session: str, *, on_screen: bool) -> None:
        self.backgrounded.pop(session, None)
        self.withdraw_notification(session)
        if on_screen:
            self.conversation = Conversation()
            self.drawer.clear()
            self.drawer.refresh()
            self.update_canvas()
        self.load_history()

    def open_past(self, session: str) -> None:
        if session == self.session or not self._leave():
            return
        self.withdraw_notification(session)
        past_open = self.history_jobs.open
        # Shown at once and kept by its session until the Harness has made it
        # current, so its events reach it while resume is under way.
        live = self.backgrounded.get(session)
        if live is not None:
            self.conversation = live
            self.drawer.clear()
            self.drawer.refresh()

        def opened(past) -> None:
            if live is None:
                self.conversation = self._restored(session, past)
                self.drawer.clear()
            else:
                self.backgrounded.pop(session, None)
            self.drawer.refresh()
            self.load_history()
            self.update_canvas()
            self.restore_waiting(session)

        self.background(lambda: past_open.open(session), opened)

    def restore_waiting(self, session: str) -> None:
        """Bring back the cards of requests and forms the Engine still waits
        on, which a restart of the drawer lost while the Engine kept them."""
        requests, hearing = self.requests, self.hearing

        def heard() -> None:
            for event in requests.waiting(session):
                hearing.heard(event)

        self.background(heard, lambda _result: None)

    def show_all_changes(self) -> None:
        """Every question's changes that made commits, in the order asked, read
        together so they open in that order; the newest is left on screen."""
        self._show_changes([t for t in self.conversation.turns if t.commits])

    def show_changes(self, turn: Turn) -> None:
        """What a question changed, on the Canvas; a comment on it is asked."""
        self._show_changes([turn])

    def _show_changes(self, turns: list[Turn]) -> None:
        def commented(path: str, lines: tuple[int, int], text: str) -> None:
            self.ask(comment(path, lines, text))

        changes = self.changes
        # Read off the main loop: another Conversation may be on screen by then.
        session = self.session

        def shown(reads: list[ChangesRead]) -> None:
            for turn, read in zip(turns, reads, strict=True):
                note = changes_note(read)
                if note is not None:
                    turn.note = note
                    self.drawer.redraw(turn)
                else:
                    self.drawer.show_changes(
                        turn.question, read.files, commented, session
                    )
            self.drawer.refresh()

        self.background(lambda: [changes.read(turn.commits) for turn in turns], shown)

    def ask_to_go_back(self, turn: Turn, again: bool = False) -> None:
        """Say what going back loses, and go back only on the person's yes."""
        dialog = going_back_dialog(
            going_back_view(self.conversation.turns, turn, again=again)
        )
        dialog.connect(
            "response",
            lambda _d, response: response == "back" and self.go_back(turn, again),
        )
        dialog.present(self.drawer)

    def go_back(self, turn: Turn, again: bool = False) -> None:
        """Go back to before a question: the Engine puts its files back and
        drops what came after; the question is sent ``again``, or returns to
        the composer to be changed."""
        if self.session is None:
            return
        going_back, session = self.going_back, self.session
        questions = questions_dropped(self.conversation.turns, turn)

        def went(result: WentBack) -> None:
            note = went_back_note(result)
            if note is not None:
                turn.note = note
            else:
                self.conversation = self._restored(session, result.past)
                self.drawer.clear()
                self.update_canvas()
                if again:
                    self.ask(turn.question)
                else:
                    self.drawer.draft(turn.question)
            self.drawer.refresh()

        self.background(
            lambda: going_back.go_back(session, turn.message, questions), went
        )

    @property
    def in_auto_mode(self) -> bool:
        return self.auto_mode_setting.auto_mode()

    def set_auto_mode(self, on: bool) -> None:
        self.turn_auto_mode.keep(on=on)
        if self.drawer is not None:
            self.drawer.refresh()
        self.background(self.turn_auto_mode.free, self._freed)
        self.background(self.turn_auto_mode.restart, lambda _r: None)

    def _freed(self, decisions: list[Decision]) -> None:
        for decision in decisions:
            self.reports.deliver(decision)

    def _restored(self, session: str, past) -> Conversation:
        """A past Conversation with its tokens and Program cards, which
        the Engine's history does not carry and the log does."""
        return Conversation.restored(
            past,
            tokens_spent=self.log.tokens_spent(session),
            changes=self.log.changes_by_question(session),
            proposals=self.log.proposals_by_question(session),
        )

    def new_conversation(self, folder: Path | None = None) -> bool:
        """A new Conversation, in ``folder``'s Project or in none; False if the
        one on screen cannot be left yet."""
        if not self._leave():
            return False
        self.conversation = Conversation()
        self.harness.new_conversation(folder)
        self.drawer.clear()
        self.drawer.refresh()
        self.drawer.entry.grab_focus()
        self.load_history()
        self.update_canvas()
        return True

    def _leave(self) -> bool:
        """Keep the Conversation on screen while Osiris still works on it;
        False while its first question is on the way, as it has no session
        to be kept by until the Engine opens one."""
        if not self.conversation.busy:
            return True
        if self.session is None:
            return False
        self.backgrounded[self.session] = self.conversation
        return True

    def ask(self, text: str, references: tuple[Reference, ...] = ()) -> None:
        self.asking.ask(text, references)
        self.drawer.refresh()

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
        self._refresh()

    def _listen(self) -> None:
        """Pass the Engine's events to the main loop, for good."""
        self.connection.run(self)

    def engine_connected(self, connected: Connection) -> None:
        self.engine_reached = True
        self.engine_pid = connected.pid
        self._use(connected)
        GLib.idle_add(self._refresh)
        GLib.idle_add(lambda: self.refresh_offers() or False)
        GLib.idle_add(self.start_waiting)
        GLib.idle_add(lambda: self.load_history() or False)

    def _use(self, connection: Connection) -> None:
        engine = connection.engine
        self.accounts: Accounts = connection.accounts
        self.skills: Skills = engine
        self.servers: Servers = engine
        self.contexts: Contexts = engine
        self.skill_details: SkillDetails = engine
        self.saved: SavedRules = engine
        self.requests: Requests = engine

    def engine_event(self, event: Event) -> None:
        self.hearing.heard(event)

    def engine_unreachable(self, message: str) -> None:
        self.problem = message
        GLib.idle_add(self._refresh)

    def _conversation_of(self, session: str) -> Conversation | None:
        """The Conversation an event is for: one kept working off screen, the
        one on screen, or none."""
        if session in self.backgrounded:
            return self.backgrounded[session]
        return self.conversation if session == self.session else None

    def _subscribers(self) -> tuple[Callable[[Change], None], ...]:
        """The jobs that react to a change, in the order they hear it. Why the
        order matters is in docs/ARCHITECTURE.md, under "How the window hears
        about changes"."""
        return (
            self._draw,
            self._open_web_page,
            self._mark_unread,
            self._notify_change,
            self._log_steps,
            self._end_answer,
        )

    def _looking_at(self, conversation: Conversation) -> bool:
        return self.open and conversation is self.conversation

    def _draw(self, change: Change) -> None:
        conversation = self._conversation_of(change.session)
        if conversation is None:
            return
        conversation.apply(change)
        self.drawer.refresh()

    def _open_web_page(self, change: Change) -> None:
        conversation = self._conversation_of(change.session)
        if (
            isinstance(change, ToolCalled)
            and change.name == Action.FETCH
            and conversation is self.conversation
            and isinstance(url := change.input.get("url"), str)
        ):
            self.drawer.open_page(url)

    def _mark_unread(self, change: Change) -> None:
        conversation = self._conversation_of(change.session)
        if conversation is not None and isinstance(change, Finished | Stopped | Failed):
            self.unread.ended(change, looking=self._looking_at(conversation))

    def _notify_change(self, change: Change) -> None:
        """The desktop is told of a card, or of an answer that ended unread,
        when the person is not looking; the sidebar is told of a card."""
        conversation = self._conversation_of(change.session)
        if conversation is None:
            return
        if isinstance(change, Asking | FormAsked):
            self._waiting(change.session, conversation)
        elif becomes_unread(change, looking=self._looking_at(conversation)):
            self._notify(change.session, conversation)

    def _log_steps(self, change: Change) -> None:
        """The commands each question ran, as the log has them."""
        conversation = self._conversation_of(change.session)
        if conversation is not None and isinstance(
            change, ToolFinished | Finished | Stopped | Failed
        ):
            ran = self.log.ran_by_question(change.session)
            conversation.ran(ran[-1] if ran else [])
            self._refresh()

    def _end_answer(self, change: Change) -> None:
        conversation = self._conversation_of(change.session)
        if conversation is not None and isinstance(change, Finished | Stopped | Failed):
            self._ended(change.session, conversation)

    def _mark_read(self, session: str) -> None:
        self.unread.read(session)
        self.withdraw_notification(session)

    def _waiting(self, session: str, conversation: Conversation) -> None:
        """A card opened: the sidebar says so, and so does the desktop when
        the person is not looking at it."""
        if not (self.open and conversation is self.conversation):
            self._notify(session, conversation)
        self.load_history()

    def _notify(self, session: str, conversation: Conversation) -> None:
        notice = notice_of(conversation)
        notification = Gio.Notification.new(notice.title)
        notification.set_body(notice.body)
        notification.set_default_action_and_target(
            "app.open-conversation", GLib.Variant("s", session)
        )
        self.send_notification(session, notification)

    def _ended(self, session: str, conversation: Conversation) -> None:
        """An answer is over. One that ended off screen is let go, for the
        history to show; the changes and the Canvas are the screen's."""
        self.admin_answer(session, None)
        self.backgrounded.pop(session, None)
        log, harness, home = self.log, self.harness, self.home
        history = ProgramHistory(self.programs())

        def credit() -> None:
            try:
                folder = harness.folder_of(session)
            except HttpError:
                folder = None  # Deleted meanwhile: nothing of its own to credit.
            project = project_program(folder, home) if folder is not None else None
            credit_shell_commits(log, history, session, project)

        ended = conversation.turns[-1] if conversation.turns else None

        def credited(_result) -> None:
            # A question asked meanwhile is the latest now; the ended one's
            # changes come back when the Conversation is opened again.
            latest = conversation.turns[-1] if conversation.turns else None
            if conversation is self.conversation and latest is ended:
                self._changed(session, conversation)
            self.load_history()

        self.background(credit, credited)

    def _changed(self, session: str, conversation: Conversation) -> None:
        """Put what the answer on screen changed and proposed under it."""
        asked = self.log.changes_by_question(session)
        changes = asked[-1] if asked else []
        conversation.changed(changes)
        proposed = self.log.proposals_by_question(session)
        conversation.proposed(proposed[-1] if proposed else [])
        worked_on = [c.program for c in changes if c.program]
        if worked_on:
            harness, folder = self.harness, self.home / CODE_DIR / worked_on[0]
            self.background(
                lambda: harness.worked_on(session, folder),
                lambda _r: self.load_history(),
            )
        self.update_canvas()

    def _refresh(self) -> bool:
        self.drawer.refresh()
        return False

    def _restyle(self) -> None:
        if self.drawer is not None:
            self.drawer.refresh(restyle=True)
            self.drawer.canvas.restyle(self.look.scheme, self.look.theme)

"""Builds Thoth and starts it. The launcher in apps/harness calls main()."""

import os
import sys
import time
from collections.abc import Callable
from pathlib import Path

from osiris.apps import tools_command
from osiris.platform import (
    FileSystem,
    Identity,
    ProcFs,
    RealFileSystem,
    SubprocessRunner,
    SystemIdentity,
    UrllibClient,
)
from osiris.programs.programs import Programs
from osiris.provision.upgrade import Upgrade
from osiris.records.tools import RECORD_FILE, ToolRecord
from osiris.themes.terminal import palette

from thoth.accounts import ModelSelection
from thoth.bootstrap.admin_object import AdminObject
from thoth.bootstrap.connection import EngineConnection
from thoth.bootstrap.engine_access import EngineAccess
from thoth.bootstrap.engines import ENGINES
from thoth.bootstrap.not_connected import NotConnected
from thoth.bootstrap.service_events import EngineServiceEvents
from thoth.connectors import HARNESS_TOOLS, OWN_TOOLS as TOOLS
from thoth.conversations import (
    AnswerRecords,
    AnswerWork,
    Archive,
    Ask,
    AskingChange,
    AskingJobs,
    Change,
    ConversationNotices,
    Delete,
    Hearing,
    HistoryDetails,
    HistoryJobs,
    LiveConversations,
    LoadHistory,
    OpenPast,
    Queue,
    RestoreWaiting,
    ScreenPresence,
    Stop,
    TakeBack,
    Unread,
    WorkspaceParts,
    WorkspaceReads,
)
from thoth.conversations.adapters.unread_file import UnreadFile
from thoth.engine import Engine, ModelRef
from thoth.harness import Harness
from thoth.log import LOG_FILE, HarnessLog
from thoth.media import MediaSettings
from thoth.media.adapters.fal_key_file import FileFalKey
from thoth.media.adapters.limit_setting_file import FileLimitSetting
from thoth.permissions import (
    AdminRequests,
    AnswerApproval,
    AnswerForm,
    AskThePerson,
    AutoMode,
    PermissionJobs,
    Policies,
    RequestPolicy,
    SavedRuleJobs,
    TurnAutoMode,
    agent_environment,
)
from thoth.permissions.adapters.auto_mode_file import AutoModeFile
from thoth.permissions.adapters.dbus_admin import DBusAdminCall
from thoth.programs import GoBack, ProgramChange, ProgramJobs, ShowChanges
from thoth.programs.adapters.osiris_programs import OsirisPrograms
from thoth.settings import load_models
from thoth.tools import ConnectorJobs, SkillJobs
from thoth.tools.adapters.config_file import EngineConfigFile
from thoth.tools.adapters.log_decisions import LogDecisions
from thoth.tools.adapters.skill_shelf import FileSkillShelf
from thoth.ui.app import Application
from thoth.ui.background import off_main_loop
from thoth.ui.cinnamon_extension import CinnamonExtension, session_bus
from thoth.ui.given import Given
from thoth.ui.launcher import GioLauncher
from thoth.ui.look_parts import LookParts
from thoth.ui.main_loop import MainLoopReports, call_on_main_loop, on_main_loop
from thoth.ui.window_notices import WindowNotices
from thoth.upgrade import MARKER as THOTH_MARKER
from thoth.way_in.admin_ingress import AdminIngress
from thoth.way_in.engine_state import EngineState
from thoth.way_in.in_process import InProcessClient
from thoth.way_in.in_process_accounts import InProcessAccounts
from thoth.way_in.in_process_auto_mode import InProcessAutoMode
from thoth.way_in.in_process_cards import InProcessCards
from thoth.way_in.in_process_connectors import InProcessConnectors
from thoth.way_in.in_process_engine import InProcessEngine
from thoth.way_in.in_process_media import InProcessMedia
from thoth.way_in.in_process_parts import InProcessParts
from thoth.way_in.in_process_programs import InProcessPrograms
from thoth.way_in.in_process_rules import InProcessRules
from thoth.way_in.in_process_screen import InProcessScreen
from thoth.way_in.in_process_skills import InProcessSkills

RECONNECT_SECONDS = 3
#: The Engine Thoth rents, by its name in ENGINES (Thoth ADR 0003).
ENGINE = "opencode"

# The repository, or /usr/share/thoth/lib on a machine.
REPO = Path(__file__).resolve().parents[2]
# Thoth's own tool server is a script beside the window's launcher, in the
# repository's apps/harness or in /usr/share/osiris/harness on a machine.
_TOOL_SERVER_IN_REPO = REPO / "apps" / "harness" / "harness_tools.py"
#: Run by the Engine for every session; it acts through the theme engine.
HARNESS_TOOL_SERVER = str(
    _TOOL_SERVER_IN_REPO
    if _TOOL_SERVER_IN_REPO.exists()
    else Path("/usr/share/osiris/harness/harness_tools.py")
)


def watched_upgrades(files: FileSystem) -> tuple[Upgrade, ...]:
    """What the window restarts after: Osiris's setup and Thoth's (see
    thoth/upgrade.py)."""
    return Upgrade(files), Upgrade(files, THOTH_MARKER)


def harness(
    files: FileSystem,
    home: Path,
    engine: Engine,
    model: ModelRef | None,
    policy: Callable[[], RequestPolicy],
) -> Harness:
    """The Harness, built on the stand-in before the Engine connects."""
    built = Harness(
        engine,
        directory=home,
        tools=(
            (TOOLS, tools_command.command(files, sys.executable, REPO)),
            (HARNESS_TOOLS, [sys.executable, HARNESS_TOOL_SERVER]),
        ),
        policy=policy,
        connected=False,
    )
    if model is not None:
        built.use_model(None, model)
    return built


def osiris_look_parts() -> LookParts:
    """What the window's look takes from Osiris."""
    # Osiris's GTK helpers ask only for Gtk 4.0 before they import Gdk, so
    # they are imported here, after thoth.ui has set the Gdk version.
    from osiris.apps.theme_scheme import ThemeScheme
    from osiris.apps.user_css import UserCss

    return LookParts(
        user_sheet_priority=UserCss.PRIORITY,
        light_or_dark=ThemeScheme,
        palette=palette,
    )


def build(files: FileSystem, identity: Identity) -> Application:
    # Imported here for the same reason as in osiris_look_parts.
    from osiris.apps.user_css import UserCss

    home = identity.home
    runner = SubprocessRunner(sink=lambda _line: None)
    connect = ENGINES[ENGINE](files, identity, runner, UrllibClient())
    log = HarnessLog(
        files, home / LOG_FILE, records=(ToolRecord(files, home / RECORD_FILE),)
    )
    models = load_models(files, home)
    not_connected = NotConnected()
    access = EngineAccess(not_connected)

    # Auto mode allows through the Harness, so the policies are built after
    # it; the Harness reaches them only once a request comes.
    def policy() -> RequestPolicy:
        return policies.current()

    the_harness = harness(files, home, not_connected.engine, models.default, policy)
    connection = EngineConnection(
        connect,
        wait=lambda: time.sleep(RECONNECT_SECONDS),
        harness=the_harness,
        log=log,
        on_connected=access.use,
    )
    auto_mode = AutoModeFile(files, home)
    policies = Policies(auto_mode, AutoMode(the_harness, log), AskThePerson(log))
    engine_config = EngineConfigFile(files, home)
    programs = Programs(files, runner, home)
    catalog = OsirisPrograms(programs)
    reports = MainLoopReports[Change]()
    engine_reports = MainLoopReports[EngineState]()

    def listen() -> None:
        os.environ.update(agent_environment(os.environ))
        connection.run(EngineServiceEvents(engine_client, hearing.heard))

    engine_client = InProcessEngine(engine_reports, engine_reports.report, listen)
    program_reports = MainLoopReports[ProgramChange]()
    asking_reports = MainLoopReports[AskingChange]()
    live = LiveConversations()

    def run_answer_work[T](work: Callable[[], T], done: Callable[[T], None]) -> None:
        def failed(error: Exception) -> None:
            print(str(error), file=sys.stderr)
            engine_client.work_failed(error)

        off_main_loop(work, done, failed)

    answer_work = AnswerWork(
        live,
        AnswerRecords(log, lambda: catalog, the_harness, home),
        run_answer_work,
        reports,
    )
    reports.subscribe(live.apply, answer_work.ran, answer_work.ended)
    asking_reports.subscribe(live.opened)
    unread = Unread(UnreadFile(files, home))
    screens = ScreenPresence()
    notices = ConversationNotices(
        live,
        screens,
        unread,
        WindowNotices(
            lambda session, notification: application.send_notification(
                session, notification
            ),
            lambda session: application.withdraw_notification(session),
        ),
        on_main_loop,
    )
    reports.subscribe(notices.changed)
    processes = ProcFs()
    admin_requests = AdminRequests(processes, the_harness, log, uid=identity.uid)
    permission_jobs = PermissionJobs(
        AnswerApproval(the_harness, log), AnswerForm(the_harness), SavedRuleJobs(log)
    )
    hearing = Hearing(the_harness, reports)

    def card_report(change: Change) -> None:
        on_main_loop(lambda: reports.deliver(change))

    cards = InProcessCards(
        permission_jobs.approval,
        permission_jobs.form,
        admin_requests,
        RestoreWaiting(lambda: access.current.engine, hearing.heard),
        card_report,
    )
    reports.subscribe(cards.ended)
    account_client = InProcessAccounts(
        lambda: access.current.accounts,
        ModelSelection(files, home, models, the_harness.use_model),
        InProcessMedia(
            MediaSettings(FileFalKey(files, home), FileLimitSetting(files, home))
        ),
    )
    connector_client = InProcessConnectors(
        ConnectorJobs(engine_config), lambda: access.current.engine
    )
    workspace = WorkspaceReads(
        WorkspaceParts(
            home,
            the_harness.known_folder,
            live.get,
            lambda: runner,
            lambda: catalog,
            log.programs_of,
            connector_client.states,
            lambda: access.current.engine,
            account_client.models,
            lambda: account_client.settings().default,
        )
    )
    given = Given(
        home=home,
        admin_method=AdminObject(
            AdminIngress(admin_requests, card_report),
            DBusAdminCall,
            lambda: engine_client.state().pid,
            lambda session: live.get(session) is not None,
        ).method_call,
        upgrades=watched_upgrades(files),
        user_css=UserCss(home / ".config" / "gtk-4.0" / "gtk.css"),
        look_parts=osiris_look_parts(),
        launcher=GioLauncher(),
        extension=CinnamonExtension(session_bus),
        client=InProcessClient(
            InProcessParts(
                AskingJobs(
                    ask=Ask(the_harness, asking_reports),
                    queue=Queue(the_harness, asking_reports),
                    take_back=TakeBack(the_harness),
                    stop=Stop(the_harness),
                ),
                HistoryJobs(
                    load=LoadHistory(the_harness, log, files.exists, home),
                    open=OpenPast(the_harness, notices),
                    archive=Archive(the_harness, notices),
                    delete=Delete(the_harness, notices),
                    details=HistoryDetails(
                        live,
                        unread,
                        log,
                        lambda: the_harness.running,
                        the_harness.known_folder,
                    ),
                    on_main=call_on_main_loop,
                ),
                GoBack(the_harness, log),
                reports,
                asking_reports,
                cards,
                InProcessPrograms(
                    ProgramJobs(programs, program_reports),
                    ShowChanges(programs),
                    program_reports,
                ),
                account_client,
                InProcessSkills(
                    SkillJobs(
                        engine_config,
                        FileSkillShelf(files, home),
                        LogDecisions(log),
                        home,
                    ),
                    lambda: access.current.engine,
                    lambda: access.current.engine,
                ),
                connector_client,
                InProcessRules(
                    permission_jobs.saved_rules, lambda: access.current.engine
                ),
                InProcessAutoMode(
                    auto_mode,
                    TurnAutoMode(auto_mode, the_harness, policies),
                    card_report,
                    lambda work: run_answer_work(work, lambda _: None),
                ),
                workspace,
                engine_client,
                InProcessScreen(
                    lambda session, visible: notices.show(
                        "window", session, visible=visible
                    ),
                    live.all,
                    unread.sessions,
                ),
            )
        ),
    )
    application = Application(given)
    return application


def main() -> int:
    return int(build(RealFileSystem(), SystemIdentity()).run(sys.argv))

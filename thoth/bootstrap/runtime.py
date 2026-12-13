"""Assemble the service use cases and adapters without a Screen."""

import os
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from osiris.apps import tools_command
from osiris.platform import (
    FileSystem,
    Identity,
    ProcFs,
    SubprocessRunner,
    UrllibClient,
)
from osiris.programs.programs import Programs
from osiris.records.tools import RECORD_FILE, ToolRecord

from thoth.accounts import Accounts, ModelSelection
from thoth.bootstrap.admin_object import AdminObject
from thoth.bootstrap.connection import Connected, EngineConnection
from thoth.bootstrap.engine_access import EngineAccess
from thoth.bootstrap.engines import ENGINES
from thoth.bootstrap.not_connected import NotConnected
from thoth.bootstrap.runtime_parts import Runtime
from thoth.bootstrap.runtime_reports import RuntimeReports
from thoth.bootstrap.service_events import EngineServiceEvents
from thoth.connectors import HARNESS_TOOLS, OWN_TOOLS as TOOLS
from thoth.conversations import (
    AnswerRecords,
    AnswerWork,
    Archive,
    Ask,
    AskingJobs,
    Change,
    ConversationNotices,
    ConversationRefreshed,
    Delete,
    Hearing,
    HistoryDetails,
    HistoryJobs,
    KeepAttachment,
    LiveConversations,
    LoadHistory,
    Notices,
    OfferedPicks,
    OpenPast,
    PastRecords,
    Projects,
    Queue,
    RecoverConversations,
    RestoreWaiting,
    ScreenPresence,
    Stop,
    TakeBack,
    Unread,
    WebPictures,
    WorkspaceParts,
    WorkspaceReads,
)
from thoth.conversations.adapters.attachment_files import AttachmentFiles
from thoth.conversations.adapters.picture_sites_file import PictureSitesFile
from thoth.conversations.adapters.project_files import ProjectFiles
from thoth.conversations.adapters.projects_file import ProjectsFile
from thoth.conversations.adapters.unread_file import UnreadFile
from thoth.conversations.adapters.web_embeds import WebEmbeds
from thoth.engine import Engine, ModelRef, Stopped
from thoth.glib_loop import MainLoopReports, call_on_main_loop, on_main_loop
from thoth.harness import Harness
from thoth.log import LOG_FILE, HarnessLog
from thoth.loop_work import LoopWork
from thoth.media import MediaSettings
from thoth.media.adapters.fal_key_file import FileFalKey
from thoth.media.adapters.ffmpeg_stills import FfmpegStills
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
from thoth.programs import GoBack, ProgramJobs, ShowChanges
from thoth.programs.adapters.osiris_programs import OsirisPrograms
from thoth.settings import load_models
from thoth.tools import ConnectorJobs, SkillJobs
from thoth.tools.adapters.config_file import EngineConfigFile
from thoth.tools.adapters.log_decisions import LogDecisions
from thoth.tools.adapters.skill_shelf import FileSkillShelf
from thoth.way_in.admin_ingress import AdminIngress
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


def made_now() -> str:
    """When a Project is made, as an ISO time."""
    return datetime.now(UTC).isoformat(timespec="seconds")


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


def restore_live(
    recovery: RecoverConversations,
    harness: Harness,
    details: HistoryDetails,
    connected: Connected,
    report: Callable[[Change], None],
) -> frozenset[str]:
    # A card waits only in a running answer; the rest load when a Screen
    # shows them.
    active = harness.active_sessions()
    recovery.restore_sessions(active)
    active = harness.restore_running(active)
    lost = call_on_main_loop(
        lambda: details.restore_running(active, restarted=connected.restarted)
    )
    for session in lost:
        report(Stopped(session))
    return active


def model_use(
    the_harness: Harness, live: LiveConversations, changes: MainLoopReports[Change]
) -> Callable[[str | None, ModelRef], None]:
    """Switch to a chosen model, and put it in play on the session's live
    Conversation, which Screens take their snapshots from; every Screen
    following it is told."""

    def use(session: str | None, model: ModelRef) -> None:
        the_harness.use_model(session, model)
        if session is not None:
            on_main_loop(lambda: chosen(session, model))

    def chosen(session: str, model: ModelRef) -> None:
        live.chose(session, model)
        changes.deliver(ConversationRefreshed(session))

    return use


def keep_listed_levels(selection: ModelSelection, accounts: Accounts) -> None:
    """A model list that cannot be read or parsed is unknown: the saved level
    stays, and the connection goes on to restore what was running."""
    try:
        models = accounts.models()
    except Exception:
        return
    selection.keep_listed(models)


def report_work_failure(engine: InProcessEngine, error: Exception) -> None:
    print(str(error), file=sys.stderr)
    engine.work_failed(error)


def kept_attachments(files: FileSystem, home: Path, *, recover: bool) -> KeepAttachment:
    store = AttachmentFiles(files, home)
    if recover:
        store.forget_old_unsent(time.time())
    return KeepAttachment(store)


def build_runtime(
    files: FileSystem,
    identity: Identity,
    notice_sink: Notices,
    *,
    connect: Callable[[], Connected] | None = None,
    recover: bool = False,
) -> Runtime:
    # Before any thread runs: the Engine and the commands it starts inherit it.
    os.environ.update(agent_environment(os.environ))
    home = identity.home
    runner = SubprocessRunner(sink=lambda _line: None)
    log = HarnessLog(
        files, home / LOG_FILE, records=(ToolRecord(files, home / RECORD_FILE),)
    )
    models = load_models(files, home)
    access = EngineAccess(NotConnected())

    # Auto mode allows through the Harness, so the policies are built after
    # it; the Harness reaches them only once a request comes.
    def policy() -> RequestPolicy:
        return policies.current()

    the_harness = harness(files, home, access.current.engine, models.default, policy)

    def on_connected(connected: Connected) -> None:
        access.use(connected)
        keep_listed_levels(selection, connected.accounts)
        if recover:
            active = restore_live(
                recovery, the_harness, history_details, connected, events.changes.report
            )
            for session in active:
                restore_waiting(session)

    connection = EngineConnection(
        connect or ENGINES[ENGINE](files, identity, runner, UrllibClient()),
        wait=lambda: time.sleep(RECONNECT_SECONDS),
        harness=the_harness,
        log=log,
        on_connected=on_connected,
    )
    auto_mode = AutoModeFile(files, home)
    policies = Policies(auto_mode, AutoMode(the_harness, log), AskThePerson(log))
    engine_config = EngineConfigFile(files, home)
    programs = Programs(files, runner, home)
    catalog = OsirisPrograms(programs)
    events = RuntimeReports()

    def listen() -> None:
        connection.run(
            EngineServiceEvents(
                engine_client,
                hearing.heard,
                on_main_loop,
                recovery.reconcile_ending if recover else lambda _: None,
            )
        )

    engine_client = InProcessEngine(events.engine, events.engine.report, listen)
    live = LiveConversations()

    work = LoopWork(lambda error: report_work_failure(engine_client, error))
    answer_work = AnswerWork(
        live,
        AnswerRecords(log, lambda: catalog, the_harness, home),
        work.run,
        events.changes,
    )
    events.changes.subscribe(live.apply, answer_work.ran, answer_work.ended)
    events.asking.subscribe(live.opened)
    unread = Unread(UnreadFile(files, home))
    projects = Projects(ProjectsFile(files, home), made_now)
    history_details = HistoryDetails(
        live,
        unread,
        PastRecords(log, AttachmentFiles(files, home)),
        lambda: the_harness.running,
        the_harness.known_folder,
    )
    recovery = RecoverConversations(
        the_harness.resume,
        history_details.conversation,
        history_details.opened,
        call_on_main_loop,
    )
    notices = ConversationNotices(
        live,
        ScreenPresence(),
        unread,
        notice_sink,
        on_main_loop,
    )
    events.changes.subscribe(notices.changed)
    admin_requests = AdminRequests(ProcFs(), the_harness, log, uid=identity.uid)
    permission_jobs = PermissionJobs(
        AnswerApproval(the_harness, log), AnswerForm(the_harness), SavedRuleJobs(log)
    )
    hearing = Hearing(the_harness, events.changes, AttachmentFiles(files, home))
    restore_waiting = RestoreWaiting(
        lambda: access.current.engine, lambda event: hearing.heard(event, restored=True)
    )

    def card_report(change: Change) -> None:
        on_main_loop(lambda: events.changes.deliver(change))

    cards = InProcessCards(
        permission_jobs.approval,
        permission_jobs.form,
        admin_requests,
        restore_waiting,
        card_report,
    )
    selection = ModelSelection(
        files, home, models, model_use(the_harness, live, events.changes)
    )
    account_client = InProcessAccounts(
        lambda: access.current.accounts,
        selection,
        InProcessMedia(
            MediaSettings(FileFalKey(files, home), FileLimitSetting(files, home))
        ),
    )
    connector_client = InProcessConnectors(
        ConnectorJobs(engine_config), lambda: access.current.engine
    )
    picks = OfferedPicks(home, catalog.files, connector_client.offered, Path.resolve)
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
            ProjectFiles(runner, home).files,
        )
    )
    attachments = kept_attachments(files, home, recover=recover)
    client = InProcessClient(
        InProcessParts(
            AskingJobs(
                ask=Ask(
                    the_harness, events.asking, attachments, FfmpegStills(runner), picks
                ),
                queue=Queue(the_harness, events.asking, attachments, picks),
                take_back=TakeBack(the_harness),
                stop=Stop(the_harness),
            ),
            HistoryJobs(
                load=LoadHistory(
                    the_harness,
                    log,
                    files.exists,
                    home,
                    projects,
                ),
                open=OpenPast(the_harness, notices),
                archive=Archive(the_harness, notices),
                delete=Delete(the_harness, notices, AttachmentFiles(files, home)),
                details=history_details,
                projects=projects,
                on_main=call_on_main_loop,
            ),
            GoBack(the_harness, log),
            events.changes,
            events.asking,
            cards,
            InProcessPrograms(
                ProgramJobs(programs, events.programs),
                ShowChanges(programs),
                events.programs,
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
            InProcessRules(permission_jobs.saved_rules, lambda: access.current.engine),
            InProcessAutoMode(
                auto_mode,
                TurnAutoMode(auto_mode, the_harness, policies),
                card_report,
                lambda job: work.run(job, lambda _: None),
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
            attachments,
            WebPictures(
                WebEmbeds(UrllibClient(), files, home),
                PictureSitesFile(files, home),
            ),
        )
    )

    admin = AdminObject(
        AdminIngress(admin_requests, card_report),
        DBusAdminCall,
        lambda: engine_client.state().pid,
        lambda session: live.get(session) is not None,
    )
    return Runtime(client, admin, live, notices, work)

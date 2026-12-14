"""Conversations run side by side: the person can leave one while Osiris
answers it, and what it is still doing reaches it, not the one on screen."""

from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from osiris.platform import FakeFileSystem, FakeRunner
from osiris.platform.processes import FakeProcesses
from osiris.programs.programs import Programs

from tests.every_pick import EVERY_PICK
from tests.opencode_call import opencode_call
from tests.same_copies import NO_SHOWN, NO_STILLS, SAME_COPIES
from tests.test_harness import GPT, HOME, POMODORO, FakeEngine, asking_the_person
from thoth.accounts import ModelSelection
from thoth.bootstrap.not_connected import NotConnected
from thoth.conversations import (
    AnswerRecords,
    AnswerWork,
    Archive,
    Ask,
    AskingJobs,
    Conversation,
    ConversationNotices,
    Delete,
    Hearing,
    HistoryDetails,
    HistoryJobs,
    LiveConversations,
    LoadHistory,
    LoggedEngine,
    OpenPast,
    PastRecords,
    Queue,
    RestoreWaiting,
    SavedProjects,
    ScreenPresence,
    Stop,
    TakeBack,
    Unread,
    WorkspaceParts,
    WorkspaceReads,
)
from thoth.conversations.adapters.desktop_notices import DesktopNotices
from thoth.conversations.adapters.unread_file import UnreadFile
from thoth.engine import Action, Event, Finished, PastTurn, Question, Text
from thoth.glib_loop import MainLoopReports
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
    SavedRuleJobs,
    TurnAutoMode,
)
from thoth.permissions.adapters.auto_mode_file import AutoModeFile
from thoth.programs import GoBack, ShowChanges
from thoth.programs.adapters.osiris_programs import OsirisPrograms
from thoth.settings import Models
from thoth.tools import ConnectorJobs, SkillJobs
from thoth.tools.adapters.config_file import EngineConfigFile
from thoth.tools.adapters.log_decisions import LogDecisions
from thoth.tools.adapters.skill_shelf import FileSkillShelf
from thoth.ui import app as main
from thoth.ui.admin_cards import AdminCards
from thoth.ui.asking_presenter import AskingPresenter
from thoth.ui.cinnamon_extension import CinnamonExtension
from thoth.ui.conversation_history import ConversationHistory
from thoth.ui.conversation_screen import ConversationScreen
from thoth.ui.conversation_side import ConversationSide
from thoth.ui.engine_reactions import EngineReactions
from thoth.ui.entry_points import EntryPoints
from thoth.ui.model_choices import ModelChoices
from thoth.ui.ordered_actions import OrderedActions
from thoth.ui.permission_cards import PermissionCards
from thoth.ui.picker_offers import PickerOffers
from thoth.ui.placement import Placement
from thoth.ui.proposal_cards import ProposalCards
from thoth.ui.question_changes import QuestionChanges
from thoth.ui.settings_data import SettingsData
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

from .conftest import now


class FakeDrawer:
    def __init__(self) -> None:
        self.entry = SimpleNamespace(grab_focus=lambda: None)
        self.drafts: list[str] = []
        self.changes: list[tuple[str, object, Any]] = []
        self.changes_for: list[Any] = []
        self.pages: list[str] = []
        self.refreshes = 0
        self.redrawn: list[object] = []
        self.picker_refreshes = 0
        self.picker = SimpleNamespace(refresh=self._picker_refreshed)

    def _picker_refreshed(self) -> None:
        self.picker_refreshes += 1

    def clear(self) -> None:
        pass

    def refresh(self, restyle: bool = False) -> None:
        self.refreshes += 1

    def redraw(self, turn: object) -> None:
        self.redrawn.append(turn)

    def summon(self) -> None:
        pass

    def draft(self, text: str) -> None:
        self.drafts.append(text)

    def show_changes(
        self, question: str, files: object, on_comment: Any, conversation: Any = None
    ) -> None:
        self.changes.append((question, files, on_comment))
        self.changes_for.append(conversation)

    def open_page(self, at: str) -> None:
        self.pages.append(at)


class App(SimpleNamespace):
    """Stands in for the Application: its own methods, on plain state."""

    @property
    def conversation(self):
        return self.screen.current

    @conversation.setter
    def conversation(self, conversation):
        if conversation.session is not None:
            self.live.keep(conversation.session, conversation)
        self.screen.show(conversation)

    backgrounded = main.Application.backgrounded

    def __getattr__(self, name: str) -> Any:
        return getattr(main.Application, name).__get__(self)


def tool_clients(stand_in: App) -> None:
    stand_in.skill_jobs = InProcessSkills(
        stand_in.skill_jobs, lambda: stand_in.skills, lambda: stand_in.skill_details
    )
    stand_in.connector_jobs = InProcessConnectors(
        stand_in.connector_jobs, lambda: stand_in.servers
    )
    stand_in.proposal_cards = ProposalCards(
        stand_in.skill_jobs, redraw=lambda: stand_in.drawer.refresh()
    )


def setup_screen(stand_in: App) -> InProcessScreen:
    screen_client = InProcessScreen(
        lambda session, visible: stand_in.notices.show(
            "window", session, visible=visible
        ),
        stand_in.live.all,
        stand_in.unread.sessions,
    )
    stand_in.screen = ConversationScreen(
        screen_client,
        stand_in._show_presence,
        lambda session: stand_in.client.conversation(session),
    )
    # No session bus, so placement falls back on the window.
    stand_in.placement = Placement(
        lambda: stand_in.drawer,
        CinnamonExtension(lambda: None),
        stand_in.screen.visible,
    )
    return screen_client


def app() -> tuple[App, FakeEngine]:
    engine, files = FakeEngine(), FakeFileSystem()
    log = HarnessLog(files, HOME / LOG_FILE)
    harness = Harness(
        LoggedEngine(engine, log, set()),
        directory=HOME,
        policy=asking_the_person(log),
    )
    harness.use_model(None, GPT)
    live = LiveConversations()
    screens = ScreenPresence()

    stand_in = App(
        harness=harness,
        log=log,
        home=HOME,
        service_reached=True,
        live=live,
        drawer=FakeDrawer(),
        background=now,
        histories=0,
        canvases=0,
        unread=Unread(UnreadFile(files, HOME)),
        auto_mode_setting=AutoModeFile(files, HOME),
        sent=[],
        withdrawn=[],
        problem=None,
        contexts=NotConnected().engine,
        servers=NotConnected().engine,
        skills=NotConnected().engine,
        skill_details=NotConnected().engine,
        saved=NotConnected().engine,
        requests=NotConnected().engine,
        files=files,
        runner=FakeRunner(),
        _programs=OsirisPrograms(Programs(files, FakeRunner(), HOME)),
        program_history=lambda: OsirisPrograms(Programs(files, FakeRunner(), HOME)),
        program_commits=lambda: Programs(files, FakeRunner(), HOME),
        skill_jobs=SkillJobs(
            EngineConfigFile(files, HOME),
            FileSkillShelf(files, HOME),
            LogDecisions(log),
            HOME,
        ),
        connector_jobs=ConnectorJobs(EngineConfigFile(files, HOME)),
    )
    tool_clients(stand_in)
    stand_in.send_notification = lambda session, notification: stand_in.sent.append(
        (session, notification)
    )
    stand_in.withdraw_notification = stand_in.withdrawn.append
    stand_in.notices = ConversationNotices(
        live,
        screens,
        stand_in.unread,
        DesktopNotices(stand_in.send_notification, stand_in.withdraw_notification),
    )
    screen_client = setup_screen(stand_in)
    stand_in.reports = MainLoopReports()
    stand_in.reactions = EngineReactions(stand_in)
    recorder = AnswerRecords(
        log,
        lambda: stand_in.program_history(),
        SimpleNamespace(
            folder_of=lambda session: stand_in.harness.folder_of(session),
            worked_on=lambda session, folder: stand_in.harness.worked_on(
                session, folder
            ),
        ),
        HOME,
    )
    answer_work = AnswerWork(
        live,
        recorder,
        lambda job, done: stand_in.background(job, done),
        SimpleNamespace(report=stand_in.reports.deliver),
    )
    stand_in.reports.subscribe(
        stand_in.live.apply,
        answer_work.ran,
        answer_work.ended,
        stand_in.notices.changed,
    )
    # Through the Programs and Harness in place when each job runs, as some
    # tests put others in first.
    stand_in.changes = ShowChanges(
        SimpleNamespace(
            held=lambda name, commits: stand_in.program_commits().held(name, commits),
            patch=lambda name, commit: stand_in.program_commits().patch(name, commit),
        )
    )
    stand_in.going_back = GoBack(
        SimpleNamespace(
            go_back=lambda session, message: stand_in.harness.go_back(session, message),
            resume=lambda session: stand_in.harness.resume(session),
        ),
        stand_in.log,
    )
    stand_in.side = ConversationSide(stand_in)
    stand_in.entry_points = EntryPoints(stand_in)
    stand_in.picker_offers = PickerOffers(stand_in)
    stand_in.settings_data = SettingsData(stand_in)
    harness_then = SimpleNamespace(
        conversations=lambda: stand_in.harness.conversations(),
        move=lambda session, folder: stand_in.harness.move(session, folder),
        resume=lambda session: stand_in.harness.resume(session),
        archive=lambda session: stand_in.harness.archive(session),
        delete=lambda session: stand_in.harness.delete(session),
        allow_once=lambda requested: stand_in.harness.allow_once(requested),
        allow_waiting=lambda: stand_in.harness.allow_waiting(),
        restart_tools_once_idle=lambda: stand_in.harness.restart_tools_once_idle(),
        reply_failed=lambda session, request: stand_in.harness.reply_failed(
            session, request
        ),
        answer=lambda session, request, answer, reply="": stand_in.harness.answer(
            session, request, answer, reply
        ),
        answer_form=lambda session, form, answers: stand_in.harness.answer_form(
            session, form, answers
        ),
    )
    stand_in.history_jobs = HistoryJobs(
        load=LoadHistory(
            harness_then, log, files.exists, HOME, SimpleNamespace(read=SavedProjects)
        ),
        open=OpenPast(harness_then, stand_in.notices),
        archive=Archive(harness_then, stand_in.notices),
        delete=Delete(
            harness_then, stand_in.notices, SimpleNamespace(forget=lambda _: None)
        ),
        details=HistoryDetails(
            live,
            stand_in.unread,
            PastRecords(log, SimpleNamespace(sent_in=lambda _: {})),
            lambda: stand_in.harness.running,
            lambda session: stand_in.harness.known_folder(session),
        ),
        projects=SimpleNamespace(),
    )
    admin_requests = AdminRequests(
        FakeProcesses({}),
        SimpleNamespace(running_sudo=lambda: stand_in.harness.running_sudo()),
        log,
        uid=1000,
    )
    stand_in.permission_jobs = PermissionJobs(
        approval=AnswerApproval(harness_then, log),
        form=AnswerForm(harness_then),
        saved_rules=SavedRuleJobs(log),
    )
    cards = InProcessCards(
        stand_in.permission_jobs.approval,
        stand_in.permission_jobs.form,
        admin_requests,
        RestoreWaiting(
            lambda: stand_in.requests, lambda event: stand_in.hearing.heard(event)
        ),
        stand_in.reports.deliver,
    )
    stand_in.admin_cards = AdminCards(
        SimpleNamespace(
            refresh=lambda: stand_in.drawer.refresh(),
            service_reached=True,
            background=now,
        ),
        cards,
    )
    stand_in.permission_cards = PermissionCards(cards, stand_in)
    setting = stand_in.auto_mode_setting
    stand_in.turn_auto_mode = TurnAutoMode(
        setting,
        harness_then,
        Policies(setting, AutoMode(harness_then, log), AskThePerson(log)),
    )
    # Asking runs at once in the tests, through the Harness in place when
    # each job runs, as some tests put another one in first.
    harness_now = SimpleNamespace(
        ask=lambda session, question, **kwargs: stand_in.harness.ask(
            session, question, **kwargs
        ),
        send_now=lambda session, question: stand_in.harness.send_now(session, question),
        withdraw=lambda session, message: stand_in.harness.withdraw(session, message),
        stop=lambda session: stand_in.harness.stop(session),
        as_stills=lambda attachment: stand_in.harness.as_stills(attachment),
        known_folder=lambda session: stand_in.harness.known_folder(session),
    )
    asking_reports = MainLoopReports()
    at_once = SimpleNamespace(report=asking_reports.deliver)
    stand_in.client = InProcessClient(
        InProcessParts(
            AskingJobs(
                ask=Ask(harness_now, at_once, SAME_COPIES, NO_STILLS, EVERY_PICK),
                queue=Queue(harness_now, at_once, SAME_COPIES, EVERY_PICK),
                take_back=TakeBack(harness_now),
                stop=Stop(harness_now),
            ),
            stand_in.history_jobs,
            stand_in.going_back,
            stand_in.reports,
            asking_reports,
            cards,
            InProcessPrograms(SimpleNamespace(), stand_in.changes, MainLoopReports()),
            InProcessAccounts(
                lambda: NotConnected().accounts,
                ModelSelection(
                    files,
                    HOME,
                    Models(GPT, None),
                    lambda session, model: stand_in.harness.use_model(session, model),
                ),
                InProcessMedia(
                    MediaSettings(
                        FileFalKey(files, HOME), FileLimitSetting(files, HOME)
                    )
                ),
            ),
            stand_in.skill_jobs,
            stand_in.connector_jobs,
            InProcessRules(
                stand_in.permission_jobs.saved_rules, lambda: stand_in.saved
            ),
            InProcessAutoMode(
                setting,
                stand_in.turn_auto_mode,
                stand_in.reports.deliver,
                lambda work: stand_in.background(work, lambda _: None),
            ),
            WorkspaceReads(
                WorkspaceParts(
                    HOME,
                    lambda session: stand_in.harness.known_folder(session),
                    live.get,
                    lambda: stand_in.runner,
                    lambda: stand_in._programs,
                    stand_in.log.programs_of,
                    stand_in.connector_jobs.states,
                    lambda: stand_in.contexts,
                    lambda: stand_in.accounts.models(),
                    lambda: stand_in.models.default,
                    lambda _: [],
                )
            ),
            InProcessEngine(MainLoopReports(), lambda _: None),
            screen_client,
            SimpleNamespace(keep=lambda *_: None),
            SimpleNamespace(
                fetched=lambda *_: None, allowed=lambda *_: True, allow=lambda *_: None
            ),
        )
    )
    stand_in.placement.open = True
    stand_in.model_choices = ModelChoices(
        stand_in.client.accounts,
        lambda work, done: stand_in.background(work, done),
        stand_in.refresh,
        stand_in._failed,
    )
    stand_in.auto_mode_choices = OrderedActions(
        lambda work, done: stand_in.background(work, done),
        stand_in.refresh,
        stand_in._failed,
    )
    from thoth.ui.sidebar_folds import SidebarFolds

    stand_in.folds = SidebarFolds(files, HOME)
    stand_in.history = ConversationHistory(stand_in, stand_in.client)
    stand_in.question_changes = QuestionChanges(
        stand_in.client.programs, stand_in.client, stand_in
    )
    stand_in.asking = AskingPresenter(
        stand_in.client,
        lambda work, done: stand_in.background(work, done),
        lambda: stand_in.conversation,
        stand_in._failed,
    )
    asking_reports.subscribe(stand_in.live.opened)
    stand_in.client.subscribe_asking(stand_in._asking_changed)
    stand_in.client.subscribe_changes(
        *stand_in.reactions.subscribers(), stand_in.admin_cards.changed
    )
    # The tests run no main loop, so what is heard is delivered at once.
    stand_in.hearing = Hearing(
        harness, SimpleNamespace(report=stand_in.reports.deliver), NO_SHOWN
    )
    stand_in.load_history = lambda: setattr(
        stand_in, "histories", stand_in.histories + 1
    )
    stand_in.update_canvas = lambda: setattr(
        stand_in, "canvases", stand_in.canvases + 1
    )
    return stand_in, engine


def heard(stand_in: App, event: Event) -> None:
    """An event from the Engine, through the use case to the window's jobs.
    Built here, as some tests put another Harness in place first."""
    at_once = SimpleNamespace(report=stand_in.reports.deliver)
    Hearing(stand_in.harness, at_once, NO_SHOWN).heard(event)


def asked(stand_in: App, text: str) -> Conversation:
    """A question sent on the Conversation on screen, as the drawer sends it."""
    stand_in.conversation.asked(text)
    stand_in.conversation.session, _ = stand_in.harness.ask(
        stand_in.session, Question(text), directory=stand_in.directory
    )
    stand_in.conversation = stand_in.conversation
    return stand_in.conversation


def test_a_new_conversation_while_osiris_works_keeps_the_one_left_working() -> None:
    stand_in, _ = app()
    working = asked(stand_in, "make it calm")
    stand_in.new_conversation()
    assert stand_in.conversation is not working
    assert not stand_in.conversation.turns
    assert stand_in.backgrounded == {"ses_1": working}


def test_while_the_first_question_is_still_on_its_way_the_conversation_stays() -> None:
    """Until the Engine has opened its session there is nothing to keep it by,
    and nothing would reach it."""
    stand_in, _ = app()
    stand_in.conversation.asked("make it calm")
    sending = stand_in.conversation
    stand_in.new_conversation()
    assert stand_in.conversation is sending
    assert stand_in.backgrounded == {}


def test_what_osiris_still_says_off_screen_reaches_its_own_conversation() -> None:
    stand_in, _ = app()
    working = asked(stand_in, "make it calm")
    stand_in.new_conversation()
    asked(stand_in, "something else")
    heard(stand_in, Text("ses_1", "Calmer now."))
    assert working.turns[-1].answer == "Calmer now."
    assert stand_in.conversation.turns[-1].answer == ""


def test_a_conversation_ending_off_screen_is_let_go_and_leaves_the_screen_alone() -> (
    None
):
    """The history shows it from then on. What the log says changed belongs
    to the question on screen, so it is not put on that answer early."""
    stand_in, _ = app()
    asked(stand_in, "make it calm")
    stand_in.new_conversation()
    on_screen = asked(stand_in, "something else")
    stand_in.log.write("changed", summary="Applied Calm", undo={"theme": "nord"})
    histories, canvases = stand_in.histories, stand_in.canvases
    heard(stand_in, Finished("ses_1"))
    assert stand_in.backgrounded == {}
    assert on_screen.turns[-1].changes == []
    assert stand_in.canvases == canvases
    assert stand_in.histories > histories


def test_a_past_conversation_can_be_opened_while_osiris_works() -> None:
    stand_in, engine = app()
    engine.past = [PastTurn("make a timer", "Made it.", GPT)]
    working = asked(stand_in, "make it calm")
    stand_in.open_past("ses_9")
    assert [turn.answer for turn in stand_in.conversation.turns] == ["Made it."]
    assert stand_in.backgrounded == {"ses_1": working}


def test_opening_a_conversation_still_working_shows_it_as_it_goes_on() -> None:
    """Its history at the Engine is only what was said so far; the live
    Conversation is what is still arriving."""
    stand_in, engine = app()
    engine.past = [PastTurn("make it calm", "", GPT)]
    working = asked(stand_in, "make it calm")
    stand_in.new_conversation()
    other = asked(stand_in, "something else")
    stand_in.open_past("ses_1")
    assert stand_in.conversation is working
    assert stand_in.backgrounded == {"ses_2": other}
    heard(stand_in, Text("ses_1", "Calmer now."))
    assert working.turns[-1].answer == "Calmer now."


def test_the_sidebar_is_refreshed_once_a_question_has_its_session_working() -> None:
    """So the new Conversation is listed, with its spinner."""
    from gi.repository import GLib

    stand_in, _ = app()
    stand_in.ask(Question("make it calm"))
    context, deadline = GLib.MainContext.default(), time.monotonic() + 2
    while stand_in.histories == 0 and time.monotonic() < deadline:
        context.iteration(False)
    assert stand_in.histories == 1


def test_a_conversation_deleted_while_working_off_screen_is_let_go() -> None:
    """The Engine erases it, so no end will ever come to let it go."""
    stand_in, _ = app()
    asked(stand_in, "make it calm")
    stand_in.new_conversation()
    stand_in.client.delete("ses_1")
    stand_in.history.deleted("ses_1", on_screen=False)
    assert stand_in.backgrounded == {}


def test_going_back_reloads_the_conversation_and_puts_the_question_back() -> None:
    """As opencode's own undo does, so it can be sent again or changed."""
    stand_in, engine = app()
    engine.past = [
        PastTurn("make x.txt", "Made it.", GPT, "msg_1"),
        PastTurn("make y.txt", "Made it.", GPT, "msg_2"),
    ]
    stand_in.open_past("ses_9")
    engine.past = engine.past[:1]
    stand_in.question_changes.go_back(stand_in.conversation.turns[1])
    assert engine.reverted == [("ses_9", "msg_2")]
    assert [turn.question for turn in stand_in.conversation.turns] == ["make x.txt"]
    assert stand_in.drawer.drafts == ["make y.txt"]


def test_where_the_files_cannot_go_back_the_person_is_told_and_nothing_moves() -> None:
    from thoth.engine import Revert

    stand_in, engine = app()
    engine.past = [PastTurn("make x.txt", "Made it.", GPT, "msg_1")]
    stand_in.open_past("ses_9")
    engine.revert_gives = Revert((), restorable=False)
    stand_in.question_changes.go_back(stand_in.conversation.turns[0])
    assert [turn.question for turn in stand_in.conversation.turns] == ["make x.txt"]
    assert "git" in stand_in.conversation.turns[0].note
    assert stand_in.drawer.drafts == []


def test_a_question_sent_now_names_its_message_so_it_can_be_gone_back_to() -> None:
    from gi.repository import GLib

    stand_in, _ = app()
    stand_in.ask(Question("make it calm"))
    turn = stand_in.conversation.turns[-1]
    context = GLib.MainContext.default()
    for _ in range(50):
        context.iteration(False)
    assert turn.message == "msg_1"


def test_an_engine_error_while_going_back_is_told_on_the_question() -> None:
    from osiris.platform import HttpError

    stand_in, engine = app()
    engine.past = [PastTurn("make x.txt", "Made it.", GPT, "msg_1")]
    stand_in.open_past("ses_9")

    def broken(*_args: object) -> None:
        raise HttpError(500, "snapshot store unavailable")

    engine.revert = broken
    stand_in.question_changes.go_back(stand_in.conversation.turns[0])
    assert "snapshot store unavailable" in stand_in.conversation.turns[0].note


def test_trying_again_goes_back_then_sends_the_question_again() -> None:
    stand_in, engine = app()
    engine.past = [
        PastTurn("make x.txt", "Made it.", GPT, "msg_1"),
        PastTurn("make y.txt", "Made it.", GPT, "msg_2"),
    ]
    stand_in.open_past("ses_9")
    engine.past = engine.past[:1]
    stand_in.question_changes.go_back(stand_in.conversation.turns[1], again=True)
    assert engine.reverted == [("ses_9", "msg_2")]
    assert [turn.question for turn in stand_in.conversation.turns] == [
        "make x.txt",
        "make y.txt",
    ]
    assert stand_in.drawer.drafts == []


def test_a_questions_changes_come_from_its_commits_and_a_comment_reaches_thoth() -> (
    None
):
    from osiris.platform.process import Result
    from osiris.programs.programs import Programs

    from thoth.engine import FileChange
    from thoth.log import Change

    patch = "diff --git a/main.py b/main.py\n@@ -1 +1 @@\n-a\n+b"
    runner = FakeRunner(
        results={
            f"git -C {HOME}/Code/coin-flip show --format= --patch abc": Result(
                (), 0, patch
            ),
            f"git -C {HOME}/Code/coin-flip rev-list --branches HEAD": Result(
                (), 0, "abc\n"
            ),
        }
    )
    stand_in, engine = app()
    stand_in.program_commits = lambda: Programs(FakeFileSystem(), runner, HOME)
    engine.past = [PastTurn("tidy main.py", "Tidied.", GPT, "msg_1")]
    stand_in.open_past("ses_9")
    turn = stand_in.conversation.turns[0]
    turn.changes.append(
        Change(
            "coin-flip: Tidy",
            {"action": "revert_commit", "name": "coin-flip", "commit": "abc"},
            "coin-flip",
        )
    )
    stand_in.question_changes.show_changes(turn)
    question, files, on_comment = stand_in.drawer.changes[-1]
    assert (question, files) == (
        "tidy main.py",
        (FileChange("coin-flip/main.py", "modified", 1, 1, patch),),
    )
    on_comment("coin-flip/main.py", (3, 4), "Name it better.")
    assert stand_in.conversation.turns[-1].question == (
        "About coin-flip/main.py, lines 3 to 4:\n\nName it better."
    )


def test_changes_from_the_toolbar_open_each_questions_in_order_newest_last() -> None:
    """The newest, opened last, is the one on screen."""
    from osiris.platform import FakeRunner
    from osiris.platform.process import Result
    from osiris.programs.programs import Programs

    from thoth.log import Change

    def show(commit: str) -> str:
        return f"git -C {HOME}/Code/coin-flip show --format= --patch {commit}"

    patch = "diff --git a/main.py b/main.py\n@@ -1 +1 @@\n-a\n+b"
    answers = {show(c): Result((), 0, patch) for c in ("aaa", "bbb")}
    answers[f"git -C {HOME}/Code/coin-flip rev-list --branches HEAD"] = Result(
        (), 0, "aaa\nbbb\n"
    )
    runner = FakeRunner(results=answers)
    stand_in, engine = app()
    stand_in.program_commits = lambda: Programs(FakeFileSystem(), runner, HOME)
    engine.past = [
        PastTurn("make a coin flip", "Made it.", GPT, "msg_1"),
        PastTurn("thanks", "You're welcome.", GPT, "msg_2"),
        PastTurn("add --times", "Added it.", GPT, "msg_3"),
    ]
    stand_in.open_past("ses_9")
    first, _, third = stand_in.conversation.turns
    for turn, commit in ((first, "aaa"), (third, "bbb")):
        turn.changes.append(
            Change(
                "coin-flip: change",
                {"action": "revert_commit", "name": "coin-flip", "commit": commit},
                "coin-flip",
            )
        )
    stand_in.question_changes.show_all_changes()
    assert [question for question, _, _ in stand_in.drawer.changes] == [
        "make a coin flip",
        "add --times",
    ]


def test_changes_whose_program_is_gone_say_so_on_their_question() -> None:
    """As after the Program the question made was deleted."""
    from osiris.platform import CommandError, FakeRunner
    from osiris.programs.programs import Programs

    from thoth.log import Change

    show = f"git -C {HOME}/Code/coin-flip show --format= --patch abc"
    gone = CommandError(tuple(show.split()), 128, "not a git repository")
    runner = FakeRunner(
        results={
            show: gone,
            f"git -C {HOME}/Code/coin-flip rev-list --branches HEAD": gone,
        }
    )
    stand_in, engine = app()
    stand_in.program_commits = lambda: Programs(FakeFileSystem(), runner, HOME)
    engine.past = [PastTurn("make a coin flip", "Made it.", GPT, "msg_1")]
    stand_in.open_past("ses_9")
    turn = stand_in.conversation.turns[0]
    turn.changes.append(
        Change(
            "coin-flip: Add a flip",
            {"action": "revert_commit", "name": "coin-flip", "commit": "abc"},
            "coin-flip",
        )
    )
    stand_in.question_changes.show_changes(turn)
    assert stand_in.drawer.changes == []
    assert "coin-flip" in turn.note


def replaced_turn(held: str) -> tuple[App, Any]:
    """An answer with a replaced commit and its replacement, as git shows them."""
    from osiris.platform import FakeRunner
    from osiris.platform.process import Result
    from osiris.programs.programs import Programs

    from thoth.log import Change

    def patch(path: str) -> Result:
        return Result((), 0, f"diff --git a/{path} b/{path}\n@@ -1 +1 @@\n-a\n+b")

    show = f"git -C {HOME}/Code/coin-flip show --format= --patch"
    runner = FakeRunner(
        results={
            f"{show} old": patch("old.py"),
            f"{show} new": patch("new.py"),
            f"git -C {HOME}/Code/coin-flip rev-list --branches HEAD": Result(
                (), 0, held
            ),
        }
    )
    stand_in, engine = app()
    stand_in.program_commits = lambda: Programs(FakeFileSystem(), runner, HOME)
    engine.past = [PastTurn("tidy", "Tidied.", GPT, "msg_1")]
    stand_in.open_past("ses_9")
    turn = stand_in.conversation.turns[0]
    turn.changes.extend(
        Change(
            f"coin-flip: {commit}",
            {"action": "revert_commit", "name": "coin-flip", "commit": commit},
            "coin-flip",
        )
        for commit in ("old", "new")
    )
    return stand_in, turn


def test_changes_leave_out_a_commit_since_replaced() -> None:
    stand_in, turn = replaced_turn("new\n")
    stand_in.question_changes.show_changes(turn)
    _, files, _ = stand_in.drawer.changes[-1]
    assert [file.path for file in files] == ["coin-flip/new.py"]


def test_changes_all_replaced_say_so_on_their_question() -> None:
    stand_in, turn = replaced_turn("other\n")
    stand_in.question_changes.show_changes(turn)
    assert stand_in.drawer.changes == []
    assert "rewritten" in turn.note
    assert stand_in.drawer.redrawn == [turn]


def test_a_page_thoth_reads_opens_in_the_browser_group() -> None:
    """So the person can follow its sources (#197)."""

    stand_in, _ = app()
    asked(stand_in, "what is a GtkLabel?")
    page = "https://docs.gtk.org/gtk4/class.Label.html"
    heard(
        stand_in, opencode_call("ses_1", "call_1", {"url": page}, False, Action.FETCH)
    )
    heard(stand_in, opencode_call("ses_1", "call_2", {"path": "/etc/x"}, False, "read"))
    assert stand_in.drawer.pages == [page]


def test_the_page_to_open_comes_from_the_osiris_fields() -> None:
    from thoth.engine import ActionFields, ToolCalled

    stand_in, _ = app()
    asked(stand_in, "what is a GtkLabel?")
    page = "https://docs.gtk.org/gtk4/class.Label.html"
    fields = ActionFields(url=page)
    heard(stand_in, ToolCalled("ses_1", "call_1", {}, False, Action.FETCH, fields))
    assert stand_in.drawer.pages == [page]


def test_a_message_sent_now_waits_shown_while_the_engine_cuts_in() -> None:
    stand_in, engine = app()
    asked(stand_in, "count to sixty")
    stand_in.send_now(Question("stop, count to ten"))
    assert engine.cut == ["ses_1"]
    assert [w.text for w in stand_in.conversation.waiting] == ["stop, count to ten"]


def test_commits_made_in_a_shell_are_among_a_questions_changes_when_it_ends() -> None:
    """#219: the model committed with git, not commit_program."""
    from thoth.log import Change

    class History:
        def commits_since(self, name: str, _since: object) -> list[tuple[str, str]]:
            return [("abc123", "Track habits")] if name == "daily-habits" else []

        def label(self, _name: str) -> str:
            return "Daily Habits"

    stand_in, _ = app()
    stand_in.program_history = History
    on_screen = asked(stand_in, "build me a habit tracker")
    stand_in.log.write(
        "changed",
        session="ses_1",
        summary="Made Daily Habits",
        undo={"action": "trash_program", "name": "daily-habits"},
        program="daily-habits",
    )
    heard(stand_in, Finished("ses_1"))
    assert on_screen.turns[-1].changes[-1] == Change(
        "Daily Habits: Track habits",
        {"action": "revert_commit", "name": "daily-habits", "commit": "abc123"},
        "daily-habits",
    )


def test_the_canvas_is_told_which_conversation_it_shows() -> None:
    """So each Conversation's Changes tabs go and come with it (#220)."""
    stand_in, _ = app()
    del stand_in.update_canvas
    shown: list[tuple[object, object]] = []
    stand_in.drawer.show_canvas = lambda found, conversation: shown.append(
        (found, conversation)
    )
    stand_in.drawer.conversation_panel = SimpleNamespace(get_mapped=lambda: False)
    stand_in.refresh_offers = lambda: None
    asked(stand_in, "build me a timer")
    stand_in.client.workspace = SimpleNamespace(canvas=lambda *_: [])
    stand_in.update_canvas()
    assert shown == [([], "ses_1")]


def test_putting_the_drawer_away_puts_away_what_floats_beside_it() -> None:
    """Super+A, Escape and the panel button all close the drawer (#227)."""
    stand_in, _ = app()
    put_away: list[str] = []
    stand_in.drawer.hidden = lambda: put_away.append("hidden")
    stand_in.drawer.minimize = lambda: put_away.append("minimized")
    stand_in.close_drawer()
    assert put_away == ["hidden", "minimized"]


def test_turning_allow_everything_anywhere_draws_the_drawer_again() -> None:
    """So the switch beside the message box shows a change made in Settings
    (#228)."""
    stand_in, _ = app()
    drawn = stand_in.drawer.refreshes
    stand_in.set_auto_mode(True)
    assert stand_in.in_auto_mode
    assert stand_in.drawer.refreshes > drawn


class Credits:
    """Osiris's Programs' commits since a question, as git would give them."""

    def __init__(self, found: dict[str, list[tuple[str, str]]]) -> None:
        self.found = found

    def commits_since(self, name: str, _since: object) -> list[tuple[str, str]]:
        if name not in self.found:
            from osiris.platform.process import CommandError

            raise CommandError(["git", "log"], 128, f"{name} is gone")
        return self.found[name]

    def label(self, name: str) -> str:
        return name.title()


def test_an_answer_ending_off_screen_credits_the_program_it_runs_in() -> None:
    """Its Conversation was in the Program's Project all along (#219)."""
    stand_in, _ = app()
    stand_in.program_history = lambda: OsirisPrograms(
        Credits({"pomodoro": [("abc123", "Add a pause")]})
    )
    stand_in.conversation.folder = POMODORO
    asked(stand_in, "add a pause button")
    stand_in.new_conversation()
    heard(stand_in, Finished("ses_1"))
    summaries = [c.summary for c in stand_in.log.changes_by_question("ses_1")[-1]]
    assert summaries == ["Pomodoro: Add a pause"]


def test_a_gone_program_does_not_keep_the_others_from_being_credited() -> None:
    stand_in, _ = app()
    stand_in.program_history = lambda: OsirisPrograms(
        Credits({"pomodoro": [("abc123", "Add a pause")]})
    )
    stand_in.conversation.folder = POMODORO
    asked(stand_in, "tidy both")
    stand_in.log.write(
        "changed", session="ses_1", summary="Made Gone", undo=None, program="gone"
    )
    heard(stand_in, Finished("ses_1"))
    summaries = [c.summary for c in stand_in.log.changes_by_question("ses_1")[-1]]
    assert summaries == ["Made Gone", "Pomodoro: Add a pause"]


def test_a_question_asked_while_an_ended_answer_is_credited_keeps_its_own() -> None:
    """Crediting reads git off the main loop; the next question may be sent
    meanwhile, and the ended answer's changes are not that question's."""
    stand_in, _ = app()
    stand_in.program_history = lambda: OsirisPrograms(
        Credits({"pomodoro": [("abc123", "Add a pause")]})
    )
    later: list[tuple[object, object]] = []
    stand_in.background = lambda work, done: later.append((work, done))
    asked(stand_in, "add a pause button")
    heard(stand_in, Finished("ses_1"))
    following = asked(stand_in, "and a reset button").turns[-1]
    for work, done in later:
        done(work())
    assert following.changes == []


def test_changes_are_shown_for_the_conversation_they_were_asked_in() -> None:
    """The person may open another Conversation while git is read (#220)."""
    from thoth.log import Change

    stand_in, _ = app()
    stand_in.program_commits = lambda: SimpleNamespace(
        held=lambda _name, commits: commits, patch=lambda _name, _commit: ""
    )
    later: list[tuple[Any, Any]] = []
    stand_in.background = lambda work, done: later.append((work, done))
    turn = asked(stand_in, "tidy main.py").turns[-1]
    turn.changes.append(
        Change(
            "Coin Flip: Tidy",
            {"action": "revert_commit", "name": "coin-flip", "commit": "abc"},
            "coin-flip",
        )
    )
    stand_in.question_changes.show_changes(turn)
    stand_in.conversation = Conversation()
    for work, done in later:
        done(work())
    assert stand_in.drawer.changes_for == ["ses_1"]


def test_turning_allow_everything_on_clears_the_cards_waiting() -> None:
    """Review of #241."""
    from thoth.engine import ToolRequested

    stand_in, _ = app()
    on_screen = asked(stand_in, "what is in /etc")
    heard(stand_in, ToolRequested("ses_1", "per_1", Action.COMMAND, ("ls /etc",), "c1"))
    assert on_screen.turns[-1].asking is not None
    stand_in.set_auto_mode(True)
    assert on_screen.turns[-1].asking is None


def test_allow_everything_restarts_the_tool_server_only_once_answers_end() -> None:
    """Restarting it mid-answer would stop a tool call under way (review of
    #241); the model is told when the server starts again."""
    stand_in, engine = app()
    stand_in.harness = Harness(
        LoggedEngine(engine, stand_in.log, set()),
        directory=HOME,
        policy=asking_the_person(stand_in.log),
        tools=(("osiris", ["serve"]),),
    )
    stand_in.harness.use_model(stand_in.session, GPT)
    asked(stand_in, "build me a timer")
    attached = len(engine.attached)
    stand_in.set_auto_mode(True)
    assert len(engine.attached) == attached
    heard(stand_in, Finished("ses_1"))
    assert len(engine.attached) == attached + 1


def test_the_folder_still_shows_while_a_deleted_conversation_leaves_the_window() -> (
    None
):
    from osiris.platform import HttpError

    stand_in, engine = app()
    stand_in.conversation.folder = POMODORO
    asked(stand_in, "add a pause button")
    stand_in.harness.delete("ses_1")

    def deleted(_session: str) -> Path:
        raise HttpError(404, "deleted")

    engine.where = deleted
    assert stand_in.directory == POMODORO


def test_opening_a_conversation_keeps_the_changes_it_heard_off_screen() -> None:
    stand_in, _engine = app()
    original = asked(stand_in, "first")
    stand_in.new_conversation()
    heard(stand_in, Text("ses_1", "answer off screen"))
    heard(stand_in, Finished("ses_1"))

    stand_in.open_past("ses_1")

    assert stand_in.conversation is original
    assert stand_in.conversation.turns[-1].answer == "answer off screen"


def test_reopening_a_live_conversation_shows_its_off_screen_changes() -> None:
    stand_in, _engine = app()
    stand_in.program_history = lambda: OsirisPrograms(
        Credits({"pomodoro": [("abc123", "Add a pause")]})
    )
    stand_in.conversation.folder = POMODORO
    original = asked(stand_in, "add a pause button")
    stand_in.new_conversation()
    heard(stand_in, Finished("ses_1"))

    stand_in.open_past("ses_1")

    assert stand_in.conversation is original
    assert [change.summary for change in original.turns[-1].changes] == [
        "Pomodoro: Add a pause"
    ]


def test_reopening_restores_records_after_a_new_question_started_during_credit() -> (
    None
):
    stand_in, _engine = app()
    later = []
    stand_in.background = lambda work, done: later.append((work, done))
    original = asked(stand_in, "first")
    stand_in.log.write(
        "changed", session="ses_1", summary="Made Timer", program="timer", undo=None
    )
    heard(stand_in, Finished("ses_1"))
    asked(stand_in, "second")
    while later:
        work, done = later.pop(0)
        done(work())
    heard(stand_in, Finished("ses_1"))
    while later:
        work, done = later.pop(0)
        done(work())
    stand_in.new_conversation()
    stand_in.open_past("ses_1")
    while later:
        work, done = later.pop(0)
        done(work())

    assert stand_in.conversation is original
    assert [c.summary for c in original.turns[0].changes] == ["Made Timer"]
    assert original.turns[1].changes == []

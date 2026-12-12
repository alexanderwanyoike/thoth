"""The window reacts to its Engine connection: it shows when the Engine is
not reachable, takes the Engine and its accounts when it connects, and hands
each event to the Harness. The composition root builds that connection."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from osiris.apps.user_css import UserCss
from osiris.platform import FakeFileSystem, FakeIdentity, FakeRunner
from osiris.platform.processes import FakeProcesses
from osiris.programs.programs import Programs

from tests.test_harness import asking_the_person
from thoth.accounts import ModelSelection
from thoth.bootstrap.connection import Connected
from thoth.bootstrap.main import build
from thoth.bootstrap.not_connected import NotConnected
from thoth.bootstrap.service_events import EngineServiceEvents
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
    HistoryRead,
    LiveConversations,
    LoadHistory,
    OpenPast,
    Queue,
    ScreenPresence,
    Stop,
    TakeBack,
    Unread,
    WorkspaceParts,
    WorkspaceReads,
)
from thoth.conversations.adapters.unread_file import UnreadFile
from thoth.engine import Action, FormAsked, PastTurn
from thoth.glib_loop import MainLoopReports, on_main_loop
from thoth.harness import Harness
from thoth.log import HarnessLog
from thoth.media import MediaSettings
from thoth.media.adapters.fal_key_file import FileFalKey
from thoth.media.adapters.limit_setting_file import FileLimitSetting
from thoth.permissions import (
    AdminRequests,
    Answer,
    AnswerApproval,
    AnswerForm,
    Asking,
    AskThePerson,
    AutoMode,
    PermissionJobs,
    Policies,
    SavedRuleJobs,
    TurnAutoMode,
)
from thoth.permissions.adapters.auto_mode_file import AutoModeFile
from thoth.programs import BackOutcome, GoBack, ShowChanges, WentBack
from thoth.programs.adapters.osiris_programs import OsirisPrograms
from thoth.proposals import Proposal
from thoth.saved_rules import SavedRule
from thoth.settings import Models
from thoth.tools import ConnectorJobs, SkillJobs
from thoth.tools.adapters.config_file import EngineConfigFile
from thoth.tools.adapters.log_decisions import LogDecisions
from thoth.tools.adapters.skill_shelf import FileSkillShelf
from thoth.ui import app as main, conversation_history
from thoth.ui.cinnamon_extension import CinnamonExtension
from thoth.ui.given import Given
from thoth.way_in import EngineState, WorkspaceLocation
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

from .conftest import look_parts, settle

HOME = Path("/home/tester")


#: The parts of what the composition root gives that a test may replace.
FAKEABLE = frozenset(
    {
        "connection",
        "harness",
        "hearing",
        "reports",
        "skills_client",
        "program_reports",
        "extension",
        "asking_reports",
        "client",
        "auto_mode_client",
        "rules_client",
    }
)


def given(**fakes: object) -> Given:
    """What the composition root gives the window, with fakes; ``fakes``
    replace the parts of the same names."""
    unknown = set(fakes) - FAKEABLE
    assert not unknown, f"no part called {unknown}"
    files = FakeFileSystem()
    log = HarnessLog(files, HOME / "log.jsonl")
    not_connected = NotConnected()
    harness = fakes.get("harness") or Harness(
        not_connected.engine,
        directory=HOME,
        policy=asking_the_person(log),
        connected=False,
    )
    reports = fakes.get("reports") or MainLoopReports()
    asking = fakes.get("asking_reports") or MainLoopReports()
    live = LiveConversations()
    recorder = AnswerRecords(
        log, lambda: OsirisPrograms(Programs(files, FakeRunner(), HOME)), harness, HOME
    )
    work = AnswerWork(live, recorder, lambda job, done: done(job()), reports)
    reports.subscribe(live.apply, work.ran, work.ended)
    asking.subscribe(live.opened)
    unread = Unread(UnreadFile(files, HOME))
    screens = ScreenPresence()
    notices = ConversationNotices(
        live,
        screens,
        unread,
        SimpleNamespace(send=lambda *_: None, withdraw=lambda _: None),
    )
    reports.subscribe(notices.changed)
    setting = AutoModeFile(files, HOME)
    admin = AdminRequests(FakeProcesses({}), harness, log, uid=1000)
    permissions = PermissionJobs(
        AnswerApproval(harness, log), AnswerForm(harness), SavedRuleJobs(log)
    )
    cards = InProcessCards(
        permissions.approval,
        permissions.form,
        admin,
        lambda _: None,
        lambda change: on_main_loop(lambda: reports.deliver(change)),
    )
    accounts = InProcessAccounts(
        lambda: not_connected.accounts,
        ModelSelection(files, HOME, Models(None, None), harness.switch_model),
        InProcessMedia(
            MediaSettings(FileFalKey(files, HOME), FileLimitSetting(files, HOME))
        ),
    )
    connectors = InProcessConnectors(
        ConnectorJobs(EngineConfigFile(files, HOME)),
        lambda: not_connected.engine,
    )
    engine_reports = MainLoopReports()
    hearing = fakes.get("hearing") or Hearing(harness, reports)
    connection = fakes.get("connection") or FakeConnection()

    def listen():
        connection.run(EngineServiceEvents(engine_client, hearing.heard))

    engine_client = InProcessEngine(engine_reports, engine_reports.report, listen)
    workspace = WorkspaceReads(
        WorkspaceParts(
            HOME,
            harness.known_folder,
            live.get,
            FakeRunner,
            lambda: OsirisPrograms(Programs(files, FakeRunner(), HOME)),
            log.programs_of,
            connectors.states,
            lambda: not_connected.engine,
            accounts.models,
            lambda: accounts.settings().default,
        )
    )
    return Given(
        home=HOME,
        upgrades=(),
        user_css=UserCss(HOME / "gtk.css"),
        look_parts=look_parts(),
        launcher=SimpleNamespace(),
        extension=fakes.get("extension") or CinnamonExtension(lambda: None),
        client=fakes.get("client")
        or InProcessClient(
            InProcessParts(
                AskingJobs(
                    ask=Ask(harness, asking, lambda: None),
                    queue=Queue(harness, asking),
                    take_back=TakeBack(harness),
                    stop=Stop(harness),
                ),
                HistoryJobs(
                    load=LoadHistory(harness, log, files.exists, HOME),
                    open=OpenPast(harness, notices),
                    archive=Archive(harness, notices),
                    delete=Delete(harness, notices),
                    details=HistoryDetails(
                        live, unread, log, lambda: harness.running, harness.known_folder
                    ),
                ),
                GoBack(harness, log),
                reports,
                asking,
                cards,
                InProcessPrograms(
                    SimpleNamespace(any_busy=lambda: False),
                    ShowChanges(
                        SimpleNamespace(held=lambda _n, _c: [], patch=lambda _n, _c: "")
                    ),
                    fakes.get("program_reports") or MainLoopReports(),
                ),
                accounts,
                fakes.get("skills_client")
                or InProcessSkills(
                    SkillJobs(
                        EngineConfigFile(files, HOME),
                        FileSkillShelf(files, HOME),
                        LogDecisions(log),
                        HOME,
                    ),
                    lambda: not_connected.engine,
                    lambda: not_connected.engine,
                ),
                connectors,
                fakes.get("rules_client")
                or InProcessRules(
                    permissions.saved_rules, lambda: not_connected.engine
                ),
                fakes.get("auto_mode_client")
                or InProcessAutoMode(
                    setting,
                    TurnAutoMode(
                        setting,
                        harness,
                        Policies(
                            setting,
                            AutoMode(harness, log, AskThePerson(log)),
                            AskThePerson(log),
                        ),
                    ),
                    lambda change: on_main_loop(lambda: reports.deliver(change)),
                    lambda work: work(),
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


def fake_client(**calls: object) -> object:
    defaults = {
        "subscribe_changes": lambda *_subscribers: None,
        "subscribe_asking": lambda *_subscribers: None,
        "cards": SimpleNamespace(),
        "skills": SimpleNamespace(),
        "connectors": SimpleNamespace(),
        "rules": SimpleNamespace(),
        "auto_mode": SimpleNamespace(enabled=lambda: False),
        "programs": SimpleNamespace(subscribe=lambda *_: None, any_busy=lambda: False),
        "accounts": SimpleNamespace(
            settings=lambda: Models(None, None), providers=lambda: [], models=lambda: []
        ),
        "workspace": SimpleNamespace(
            location=lambda *_: WorkspaceLocation(HOME, "Home"),
            canvas=lambda *_: [],
            programs=lambda: [],
        ),
        "engine": SimpleNamespace(
            state=lambda: EngineState(
                False, "Starting the Engine...", None, starting=True
            ),
            subscribe=lambda *_: None,
            start=lambda: None,
        ),
        "screen": SimpleNamespace(
            show=lambda *args, **kwargs: False, live=lambda: {}, unread=frozenset
        ),
        "conversation": lambda _session: None,
        "history_statuses": lambda: {},
    }
    return SimpleNamespace(**(defaults | calls))


class FakeConnection:
    """Runs the steps it is given once, on the caller's thread."""

    def __init__(self, *steps: tuple[str, object]) -> None:
        self._steps = steps

    def run(self, listener) -> None:
        handlers = {
            "connected": listener.engine_connected,
            "event": listener.engine_event,
            "problem": listener.engine_unreachable,
        }
        for kind, value in self._steps:
            handlers[kind](value)


def recording(app: main.Application, *names: str) -> list[str]:
    called: list[str] = []
    for name in names:
        setattr(app, name, lambda *_args, name=name: called.append(name) or False)
    return called


def test_an_unreachable_engine_is_the_problem_the_window_shows() -> None:
    app = main.Application(
        given(
            connection=FakeConnection(
                ("problem", "The Engine is not reachable: refused")
            )
        )
    )
    called = recording(app, "refresh")

    app._listen()

    assert app.problem == "The Engine is not reachable: refused"
    assert settle(lambda: called == ["refresh"])


def test_a_connection_updates_the_window_state_without_replacing_its_client() -> None:
    accounts = object()
    app = main.Application(
        given(
            connection=FakeConnection(
                ("connected", Connected(engine=object(), accounts=accounts, pid=7))
            )
        )
    )
    called = recording(
        app, "refresh", "refresh_offers", "start_waiting", "load_history"
    )

    app._listen()

    assert app.engine_reached
    assert app.engine_pid == 7
    assert app.accounts is app.client.accounts
    assert app.accounts is not accounts
    assert settle(lambda: len(called) == 4)
    assert sorted(called) == [
        "load_history",
        "refresh",
        "refresh_offers",
        "start_waiting",
    ]


def test_each_event_is_heard_through_the_use_case() -> None:
    class FakeHearing:
        def __init__(self) -> None:
            self.events: list[str] = []

        def heard(self, event: str) -> None:
            self.events.append(event)

    hearing = FakeHearing()
    app = main.Application(
        given(connection=FakeConnection(("event", "Finished")), hearing=hearing)
    )

    app._listen()

    assert hearing.events == ["Finished"]


def test_the_window_subscribes_each_job_and_ends_the_answer_last() -> None:
    """Each job hears a change on its own, in the order docs/ARCHITECTURE.md
    gives."""

    class FakeReports:
        def __init__(self) -> None:
            self.subscribers: list[object] = []

        def subscribe(self, *subscribers: object) -> None:
            self.subscribers.extend(subscribers)

    reports = FakeReports()

    app = main.Application(given(connection=FakeConnection(), reports=reports))

    assert reports.subscribers[0].__name__ == "apply"
    assert [job.__name__ for job in reports.subscribers[1:4]] == [
        "ran",
        "ended",
        "changed",
    ]
    assert reports.subscribers[4:] == [
        app.reactions.draw,
        app.reactions.open_web_page,
        app.admin_cards.changed,
    ]


def test_the_composition_root_gives_the_window_an_engine_connection(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    app = build(FakeFileSystem(), FakeIdentity(home=Path("/home/tester")))

    assert callable(app.client.engine.start)
    assert not hasattr(app, "connection")


def test_admin_requests_are_checked_against_the_user_the_identity_names() -> None:
    from tests.fake_notices import SilentNotices
    from thoth.bootstrap.runtime import build_runtime

    runtime = build_runtime(
        FakeFileSystem(), FakeIdentity(uid=4321, home=HOME), SilentNotices()
    )
    assert runtime.admin._ingress._requests._uid == 4321


def test_the_screen_defaults_its_draft_folder_to_the_home(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    app = build(FakeFileSystem(), FakeIdentity(home=HOME))
    assert app.directory == HOME


def test_before_the_engine_connects_the_window_says_it_is_starting() -> None:
    app = main.Application(given(connection=FakeConnection()))

    assert app.footer_line() == "Starting the Engine..."


class Drawer:
    def refresh(self) -> None:
        pass


def test_a_proposed_skill_is_kept_through_the_tools_use_case() -> None:
    class FakeSkillJobs:
        def __init__(self) -> None:
            self.kept: list[object] = []

        def keep(self, proposal: object) -> None:
            self.kept.append(proposal)

    jobs = FakeSkillJobs()
    app = main.Application(given(connection=FakeConnection(), skills_client=jobs))
    app.drawer = Drawer()
    review = Proposal("review", "Reviews a change", "Read the diff.")

    app.proposal_cards.keep(review)

    assert jobs.kept == [review]


def test_the_window_redraws_when_a_programs_status_changes() -> None:
    class FakeReports:
        def __init__(self) -> None:
            self.subscribers: list[object] = []

        def subscribe(self, *subscribers: object) -> None:
            self.subscribers.extend(subscribers)

    program_reports = FakeReports()

    app = main.Application(
        given(connection=FakeConnection(), program_reports=program_reports)
    )

    assert program_reports.subscribers == [app._program_changed]


def test_expanding_asks_the_extension_the_composition_root_gives() -> None:
    asked: list[bool] = []

    class FakeExtension:
        def expand(self, expanded: bool, failed: object) -> None:
            asked.append(expanded)

    app = main.Application(
        given(connection=FakeConnection(), extension=FakeExtension())
    )
    app.drawer = SimpleNamespace(maximize=lambda: None, unmaximize=lambda: None)

    app.expand(True)

    assert asked == [True]


def test_the_window_shows_what_asking_reports() -> None:
    class FakeReports:
        def __init__(self) -> None:
            self.subscribers: list[object] = []

        def subscribe(self, *subscribers: object) -> None:
            self.subscribers.extend(subscribers)

    asking_reports = FakeReports()

    app = main.Application(
        given(connection=FakeConnection(), asking_reports=asking_reports)
    )

    assert asking_reports.subscribers[0].__name__ == "opened"
    assert asking_reports.subscribers[1:] == [app._asking_changed]


def test_going_back_asks_the_client_the_composition_root_gives() -> None:
    gone_back: list[tuple[str, str, int]] = []

    class FakeGoBack:
        def go_back(self, session: str, message: str, questions: int) -> WentBack:
            gone_back.append((session, message, questions))
            return WentBack(BackOutcome.STILL_ANSWERING)

    app = main.Application(
        given(
            connection=FakeConnection(),
            client=fake_client(go_back=FakeGoBack().go_back),
        )
    )
    app.background = lambda work, done: done(work())
    app.drawer = Drawer()
    app.conversation = Conversation(session="ses_1")
    turn = app.conversation.asked("make it calm")
    turn.message = "msg_1"

    app.question_changes.go_back(turn)

    assert gone_back == [("ses_1", "msg_1", 1)]
    assert turn.note == "Osiris is still answering; go back once it is done."


def test_archiving_goes_through_the_history_use_cases_it_is_given() -> None:
    done: list[tuple[str, str]] = []

    class History(Drawer):
        def show_history(self, _view: object) -> None:
            done.append(("shown", ""))

    def load() -> HistoryRead:
        done.append(("loaded", ""))
        return HistoryRead([], frozenset())

    client = fake_client(
        load_history=load,
        archive=lambda s: done.append(("archived", s)),
    )
    app = main.Application(given(connection=FakeConnection(), client=client))
    app.background = lambda work, then: then(work())
    app.drawer = History()

    app.history.archive("ses_1")

    assert done == [("archived", "ses_1"), ("loaded", ""), ("shown", "")]


class QuietDrawer(Drawer):
    def clear(self) -> None:
        pass

    def show_history(self, _view: object) -> None:
        pass


def history_window(client: object) -> main.Application:
    app = main.Application(given(connection=FakeConnection(), client=client))
    app.background = lambda work, then: then(work())
    app.drawer = QuietDrawer()
    app.withdraw_notification = lambda _session: None
    app.update_canvas = lambda: None
    return app


def test_opening_a_past_conversation_goes_through_the_use_case_it_is_given() -> None:
    opened: list[str] = []

    def open_past(session: str) -> Conversation:
        opened.append(session)
        talk = Conversation.restored([PastTurn("Make a timer", "Made it.", None)])
        talk.session = session
        return talk

    app = history_window(
        fake_client(
            open_past=open_past,
            load_history=lambda: HistoryRead([], frozenset()),
        )
    )

    app.open_past("ses_1")

    assert opened == ["ses_1"]
    assert [turn.question for turn in app.conversation.turns] == ["Make a timer"]


def answering_the_delete_dialog(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """The delete dialog's answer handler, once the dialog is shown."""
    chosen: list[object] = []

    class Dialog:
        def connect(self, _signal: str, handler: object) -> None:
            chosen.append(handler)

        def present(self, _parent: object) -> None:
            pass

    monkeypatch.setattr(conversation_history, "deleting_dialog", lambda _view: Dialog())
    return chosen


@pytest.mark.parametrize(("response", "gone"), [("delete", ["ses_1"]), ("cancel", [])])
def test_the_delete_dialog_deletes_through_the_use_case_only_on_delete(
    monkeypatch: pytest.MonkeyPatch, response: str, gone: list[str]
) -> None:
    chosen = answering_the_delete_dialog(monkeypatch)
    deleted: list[str] = []
    app = history_window(
        fake_client(
            delete=deleted.append,
            load_history=lambda: HistoryRead([], frozenset()),
        )
    )

    app.history.ask_to_delete("ses_1", "Make a timer")
    chosen[0](None, response)

    assert deleted == gone


def test_deleting_the_conversation_on_screen_leaves_a_new_one_drawn(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    chosen = answering_the_delete_dialog(monkeypatch)
    app = history_window(
        fake_client(
            delete=lambda _session: None,
            load_history=lambda: HistoryRead([], frozenset()),
        )
    )
    app.conversation = Conversation(session="ses_1")
    app.harness = SimpleNamespace(running=frozenset())
    drawn: list[str] = []
    app.drawer.clear = lambda: drawn.append("cleared")
    app.update_canvas = lambda: drawn.append("canvas")
    app.conversation.asked("make a timer")

    app.history.ask_to_delete("ses_1", "Make a timer")
    chosen[0](None, "delete")

    assert app.conversation.turns == []
    assert drawn == ["cleared", "canvas"]


def test_the_window_sets_auto_mode_with_one_client_command() -> None:
    done: list[str] = []

    class Redrawn(Drawer):
        def refresh(self) -> None:
            done.append("redrawn")

    client = SimpleNamespace(set=lambda *, on: done.append(f"set {on}"))
    app = main.Application(given(connection=FakeConnection(), auto_mode_client=client))
    pending = []
    app.background = lambda work, finished: pending.append((work, finished))
    app.drawer = Redrawn()

    app.set_auto_mode(True)
    app.set_auto_mode(False)
    assert done == []
    assert len(pending) == 1
    work, finished = pending.pop(0)
    finished(work())
    assert done == ["set True", "redrawn"]
    work, finished = pending.pop(0)
    finished(work())
    assert done == ["set True", "redrawn", "set False", "redrawn"]


def test_the_admin_cards_read_the_application_itself() -> None:
    """The Engine's process is known only once it connects, and the
    Conversation on screen changes, so the cards read the application, not
    a copy of it."""
    app = main.Application(given(connection=FakeConnection()))
    assert vars(app.admin_cards)["_host"] is app


def answering_window(*, rules: object = None, cards: object = None) -> main.Application:
    app = main.Application(
        given(
            connection=FakeConnection(),
            client=fake_client(
                cards=cards or SimpleNamespace(), rules=rules or SimpleNamespace()
            ),
        )
    )
    app.background = lambda work, then: then(work())
    app.drawer = Drawer()
    app.load_history = lambda: None
    return app


def test_answering_an_approval_card_goes_through_the_client() -> None:
    asking = Asking("ses_1", "per_1", Action.COMMAND, ("ls /etc",), "call_1")
    answered: list[tuple[Asking, Answer, str]] = []

    def answer(asked: Asking, how: Answer, reply: str) -> None:
        answered.append((asked, how, reply))

    app = answering_window(cards=SimpleNamespace(answer_approval=answer))
    app.permission_cards.answer_card(asking, Answer.ONCE, "")

    assert answered == [(asking, Answer.ONCE, "")]


def test_answering_a_form_goes_through_the_client() -> None:
    form = FormAsked("ses_1", "que_1", ())
    answered: list[tuple[FormAsked, dict[str, str]]] = []

    def answer(asked: FormAsked, answers: dict[str, str]) -> None:
        answered.append((asked, answers))

    app = answering_window(cards=SimpleNamespace(answer_form=answer))
    app.permission_cards.answer_form(form, {"color": "blue"})

    assert answered == [(form, {"color": "blue"})]


def test_saved_rules_are_read_and_taken_back_through_the_client() -> None:
    rule = SavedRule("rul_1", "edit", "*.css", None)
    done = []
    rules = SimpleNamespace(
        rules=lambda: done.append("read") or [rule],
        remove=lambda taken: done.append(("removed", taken)),
    )
    app = answering_window(rules=rules)

    assert app.settings_data.read_saved_rules() == [rule]
    app.settings_data.remove_saved_rule(rule)
    assert done == ["read", ("removed", rule)]


def test_work_off_the_main_loop_hands_its_result_back_to_it() -> None:
    app = main.Application(given(connection=FakeConnection()))
    results: list[int] = []
    app.background(lambda: 42, results.append)
    assert settle(lambda: results == [42])


def test_work_off_the_main_loop_that_fails_is_shown_as_the_problem() -> None:
    app = main.Application(given(connection=FakeConnection()))
    refreshed: list[bool] = []
    app.refresh = lambda: refreshed.append(True)

    def failing() -> int:
        raise OSError("the disk is full")

    app.background(failing, lambda _result: None)
    assert settle(lambda: refreshed == [True])
    assert app.problem == "the disk is full"


def test_the_window_is_reached_only_once_it_is_drawn() -> None:
    app = main.Application(given(connection=FakeConnection()))
    with pytest.raises(RuntimeError):
        app.window()


def test_history_and_a_restored_conversation_need_only_the_client() -> None:
    from thoth.status import Status

    restored = Conversation(session="ses_1", folder=HOME / "project")
    restored.tokens_spent = 35
    restored.asked("Make a timer").answer = "Made it."
    app = history_window(
        fake_client(
            open_past=lambda _session: restored,
            load_history=lambda: HistoryRead([], frozenset()),
            history_statuses=lambda: {"ses_1": Status.DONE},
            conversation=lambda _: None,
        )
    )
    app.harness = object()
    app.log = object()

    assert app.history.statuses() == {"ses_1": Status.DONE}
    app.open_past("ses_1")
    assert app.conversation.tokens_spent == 35
    assert app.conversation.folder == HOME / "project"


def test_composer_reads_an_independent_client_projection_and_hears_reports() -> None:
    from thoth.conversations import Opened, Sent

    subscribers = []
    remote = Conversation(session="ses_1")
    sent = []

    def ask(draft, turn, _references) -> None:
        sent.append(turn.question)
        remote_turn = remote.asked(turn.question)
        remote_turn.message = "msg_1"
        for subscriber in subscribers:
            subscriber(Opened(draft, "ses_1"))
            turn.message = "msg_1"
            subscriber(Sent(turn, "msg_1"))

    client = fake_client(
        ask=ask,
        subscribe_asking=lambda *jobs: subscribers.extend(jobs),
        conversation=lambda session: remote if session == "ses_1" else None,
        load_history=lambda: HistoryRead([], frozenset()),
    )
    app = history_window(client)
    app.start_waiting = lambda: False
    app.ask("Make a timer")

    assert sent == ["Make a timer"]
    assert app.session == "ses_1"
    assert app.conversation is remote
    assert app.conversation.turns[-1].message == "msg_1"


def test_model_choice_and_media_settings_use_the_fake_client() -> None:
    from thoth.engine import ModelRef

    chosen = ModelRef("provider", "chosen")
    calls = []
    media = object()
    account_client = SimpleNamespace(
        settings=lambda: Models(chosen, None),
        choose_model=lambda session, model: calls.append((session, model)),
        media=media,
    )
    app = history_window(fake_client(accounts=account_client))
    app.conversation = Conversation(session="ses_1")
    app.choose_model(chosen)

    assert calls == [("ses_1", chosen)]
    assert app.models == Models(chosen, None)
    assert app.media_settings is media


def test_a_draft_keeps_its_model_and_leaves_the_default_model() -> None:
    from thoth.engine import ModelRef

    chosen = ModelRef("provider", "chosen")
    calls = []
    account_client = SimpleNamespace(
        settings=lambda: Models(None, None),
        choose_model=lambda session, model: calls.append((session, model)),
        media=SimpleNamespace(),
    )
    app = history_window(fake_client(accounts=account_client))
    app.conversation = Conversation()
    app.choose_model(chosen)

    assert (calls, app.conversation.model) == ([], chosen)


def test_the_default_model_is_chosen_for_no_conversation() -> None:
    """Settings chooses the model new Conversations open on, and leaves the
    Conversation on screen as it is."""
    from thoth.engine import ModelRef

    chosen = ModelRef("provider", "chosen")
    calls = []
    account_client = SimpleNamespace(
        settings=lambda: Models(None, None),
        choose_model=lambda session, model: calls.append((session, model)),
        media=SimpleNamespace(),
    )
    app = history_window(fake_client(accounts=account_client))
    app.conversation = Conversation(session="ses_1")
    app.choose_default_model(chosen)

    assert calls == [(None, chosen)]


def test_model_choices_reach_the_client_in_click_order() -> None:
    from thoth.engine import ModelRef

    first, second = ModelRef("p", "first"), ModelRef("p", "second")
    chosen = []
    account_client = SimpleNamespace(
        settings=lambda: Models(None, None),
        choose_model=lambda session, model: chosen.append((session, model)),
        media=SimpleNamespace(),
    )
    app = history_window(fake_client(accounts=account_client))
    pending = []
    app.background = lambda work, done: pending.append((work, done))
    app.conversation = Conversation(session="ses_1")
    app.choose_model(first)
    app.choose_model(second)

    assert len(pending) == 1
    while pending:
        work, done = pending.pop(0)
        done(work())
    assert chosen == [("ses_1", first), ("ses_1", second)]


def test_the_window_draws_engine_state_from_its_client() -> None:
    state = EngineState(False, "Service unavailable", None)
    subscribers = []
    engine = SimpleNamespace(
        state=lambda: state, subscribe=lambda *others: subscribers.extend(others)
    )
    app = main.Application(
        given(connection=FakeConnection(), client=fake_client(engine=engine))
    )
    called = recording(
        app, "refresh", "refresh_offers", "start_waiting", "load_history"
    )

    assert app.footer_line() == "Service unavailable"
    state = EngineState(True, "", 7)
    for subscriber in subscribers:
        subscriber(state)

    assert app.engine_reached
    assert app.engine_pid == 7
    assert len(called) == 4


def test_a_local_problem_does_not_hide_why_the_engine_is_unreachable() -> None:
    engine = SimpleNamespace(
        state=lambda: EngineState(False, "Engine refused connection", None),
        subscribe=lambda *_: None,
    )
    app = main.Application(
        given(connection=FakeConnection(), client=fake_client(engine=engine))
    )

    app.problem = "the disk is full"

    assert app.footer_line() == "Engine refused connection"


def test_a_card_conflict_is_visible_while_engine_is_connected():
    engine = SimpleNamespace(
        state=lambda: EngineState(True, "", 7),
        subscribe=lambda *_: None,
    )
    app = main.Application(
        given(connection=FakeConnection(), client=fake_client(engine=engine))
    )
    recording(app, "refresh")
    app.show_card_problem(app.session, "answered on another screen")
    assert "answered on another screen" in app.footer_line()
    assert "0 tokens" in app.footer_line()
    app.clear_problem()
    assert app.footer_line() == "0 tokens  ·  allowance not reported"


def test_a_delayed_card_conflict_is_scoped_to_the_card_conversation():
    engine = SimpleNamespace(
        state=lambda: EngineState(True, "", 7), subscribe=lambda *_: None
    )
    app = main.Application(
        given(connection=FakeConnection(), client=fake_client(engine=engine))
    )
    recording(app, "refresh")
    app.conversation.session = "ses_b"
    app.show_card_problem("ses_a", "answered on another screen")
    assert "answered" not in app.footer_line()
    app.conversation.session = "ses_a"
    assert "answered on another screen" in app.footer_line()
    app.clear_problem()

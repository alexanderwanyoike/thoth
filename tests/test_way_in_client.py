from collections.abc import Callable
from types import SimpleNamespace

from tests.same_copies import NO_SHOWN, NO_STILLS, SAME_COPIES
from tests.test_harness import harness
from thoth.conversations import (
    Ask,
    AskingChange,
    AskingJobs,
    Change,
    Conversation,
    Hearing,
    Opened,
    Queue,
    Sent,
    Stop,
    TakeBack,
)
from thoth.engine import Question, Text
from thoth.way_in import Client
from thoth.way_in.in_process import InProcessClient
from thoth.way_in.in_process_parts import InProcessParts


class Reports[T]:
    def __init__(self) -> None:
        self._subscribers: list[Callable[[T], None]] = []

    def subscribe(self, *subscribers: Callable[[T], None]) -> None:
        self._subscribers.extend(subscribers)

    def report(self, value: T) -> None:
        for subscriber in self._subscribers:
            subscriber(value)


def test_asking_through_the_way_in_reports_changes_through_it() -> None:
    subject, engine, _log = harness()
    asking = Reports[AskingChange]()
    changes = Reports[Change]()
    received: list[AskingChange] = []
    heard: list[Change] = []
    client: Client = InProcessClient(
        InProcessParts(
            AskingJobs(
                Ask(subject, asking, SAME_COPIES, NO_STILLS),
                Queue(subject, asking, SAME_COPIES),
                TakeBack(subject),
                Stop(subject),
            ),
            SimpleNamespace(),
            SimpleNamespace(),
            changes,
            asking,
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
        )
    )
    client.subscribe_asking(received.append)
    client.subscribe_changes(heard.append)
    conversation = Conversation()
    turn = conversation.asked("hello")
    client.ask(conversation, turn, Question("hello"))

    assert engine.sent == [("ses_1", "hello")]
    assert received[0] == Opened(conversation, "ses_1")
    assert isinstance(received[1], Sent)
    event = Text("ses_1", "hi")
    Hearing(subject, changes, NO_SHOWN).heard(event)
    assert heard == [event]


def test_history_operations_finish_the_live_state_without_a_window() -> None:
    from pathlib import Path

    from tests.test_conversations_history import Engine, Kept
    from thoth.conversations import (
        Archive,
        Delete,
        HistoryDetails,
        HistoryJobs,
        LiveConversations,
        LoadHistory,
        OpenPast,
        PastRecords,
        SavedProjects,
        Unread,
    )
    from thoth.engine import PastTurn
    from thoth.programs import BackOutcome, WentBack

    engine = Engine()
    live, unread = LiveConversations(), Unread(Kept())
    log = SimpleNamespace(
        tokens_spent=lambda _: 10,
        changes_by_question=lambda _: [],
        proposals_by_question=lambda _: [],
    )
    home = Path("/home/tester")
    details = HistoryDetails(
        live,
        unread,
        PastRecords(log, SimpleNamespace(sent_in=lambda _: {})),
        frozenset,
        lambda _: home,
    )
    client = InProcessClient(
        InProcessParts(
            SimpleNamespace(take_back=SimpleNamespace(take_back=lambda *_: None)),
            HistoryJobs(
                LoadHistory(
                    engine,
                    log,
                    lambda _: True,
                    home,
                    SimpleNamespace(read=SavedProjects),
                ),
                OpenPast(engine, unread),
                Archive(engine, unread),
                Delete(engine, unread, SimpleNamespace(forget=lambda _: None)),
                details,
                SimpleNamespace(),
            ),
            SimpleNamespace(
                go_back=lambda *_: WentBack(
                    BackOutcome.WENT_BACK, [PastTurn("prior", "answer", None)]
                )
            ),
            Reports(),
            Reports(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
            SimpleNamespace(),
        )
    )

    opened = client.open_past("ses_1")
    assert client.conversation("ses_1") is opened
    opened.queued("queued", "next question")
    client.take_back("ses_1", "queued")
    assert not opened.waiting
    client.go_back("ses_1", "msg_1", 1)
    restored = client.conversation("ses_1")
    assert restored is not None and restored.turns[0].question == "prior"
    client.delete("ses_1")
    assert client.conversation("ses_1") is None


def test_projects_are_created_and_removed_through_the_client() -> None:
    from pathlib import Path

    from osiris.platform import FakeFileSystem

    from tests.test_conversations_history import Engine
    from thoth.conversations import (
        HistoryJobs,
        LoadHistory,
        Projects,
        SavedProject,
        SavedProjects,
    )
    from thoth.conversations.adapters.projects_file import ProjectsFile

    home = Path("/home/tester")
    made = "2026-12-12T10:00:00+00:00"
    projects = Projects(ProjectsFile(FakeFileSystem(), home), lambda: made)
    log = SimpleNamespace(programs_worked_on=list)
    client = InProcessClient(
        InProcessParts(
            SimpleNamespace(),
            HistoryJobs(
                load=LoadHistory(Engine(), log, lambda _: True, home, projects),
                open=SimpleNamespace(),
                archive=SimpleNamespace(),
                delete=SimpleNamespace(),
                details=SimpleNamespace(),
                projects=projects,
            ),
            *(SimpleNamespace() for _ in range(13)),
            SimpleNamespace(),
        )
    )

    client.create_project("Timer", "/home/tester/Code/timer")
    client.remove_project("/home/tester/Music")

    assert client.load_history().projects == SavedProjects(
        (SavedProject("Timer", home / "Code" / "timer", made),),
        frozenset({home / "Music"}),
    )

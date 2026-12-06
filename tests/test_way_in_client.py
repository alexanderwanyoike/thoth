from collections.abc import Callable
from types import SimpleNamespace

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
from thoth.engine import Text
from thoth.way_in import Client
from thoth.way_in.in_process import InProcessClient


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
        AskingJobs(
            Ask(subject, asking),
            Queue(subject, asking),
            TakeBack(subject),
            Stop(subject),
        ),
        SimpleNamespace(),
        SimpleNamespace(),
        changes,
        asking,
    )
    client.subscribe_asking(received.append)
    client.subscribe_changes(heard.append)
    conversation = Conversation()
    turn = conversation.asked("hello")
    client.ask(conversation, turn, ())

    assert engine.sent == [("ses_1", "hello")]
    assert received[0] == Opened(conversation, "ses_1")
    assert isinstance(received[1], Sent)
    event = Text("ses_1", "hi")
    Hearing(subject, changes).heard(event)
    assert heard == [event]

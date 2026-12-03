"""Each event the Engine sends goes through the Harness, and what the Harness
makes of it is reported once, for each job that reacts to it."""

from thoth.conversations import Hearing
from thoth.engine import Event, Finished


class Harness:
    def __init__(self, makes: object) -> None:
        self.makes = makes
        self.handled: list[Event] = []

    def handle(self, event: Event) -> object:
        self.handled.append(event)
        return self.makes


class Reports:
    def __init__(self) -> None:
        self.reported: list[object] = []

    def report(self, change: object) -> None:
        self.reported.append(change)


def test_a_finished_answer_is_reported_once() -> None:
    finished = Finished("ses_1")
    harness, reports = Harness(makes=finished), Reports()

    Hearing(harness, reports).heard(finished)

    assert harness.handled == [finished]
    assert reports.reported == [finished]


def test_an_event_of_another_programs_session_is_not_reported() -> None:
    """The Engine's stream carries every session, and the Harness passes on
    only its own."""
    harness, reports = Harness(makes=None), Reports()

    Hearing(harness, reports).heard(Finished("ses_other"))

    assert reports.reported == []

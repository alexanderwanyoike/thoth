"""Each event the Engine sends goes through the Harness, and what the Harness
makes of it is reported once, for each job that reacts to it."""

from pathlib import Path

from thoth.conversations import Hearing
from thoth.engine import Attachment, Event, Finished, ToolFinished, ToolPicture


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

    Hearing(harness, reports, Shown()).heard(finished)

    assert harness.handled == [finished]
    assert reports.reported == [finished]


def test_an_event_of_another_programs_session_is_not_reported() -> None:
    """The Engine's stream carries every session, and the Harness passes on
    only its own."""
    harness, reports = Harness(makes=None), Reports()

    Hearing(harness, reports, Shown()).heard(Finished("ses_other"))

    assert reports.reported == []


class Shown:
    """Keeps a tool's pictures as the attachment store does."""

    def __init__(self) -> None:
        self.kept: list[tuple[str, str, int, ToolPicture]] = []

    def keep_shown(
        self, session: str, call: str, place: int, picture: ToolPicture
    ) -> Attachment | None:
        self.kept.append((session, call, place, picture))
        return Attachment(
            f"{call}-{place}", picture.mime, picture.name, Path(f"/kept/{call}"), 3
        )


def test_a_tools_pictures_are_kept_and_reported_as_files() -> None:
    """Card 9: Screens get the kept file, never the bytes, as a socket message
    is at most 4 MiB."""
    picture = ToolPicture("image/png", "shot.png", b"png")
    finished = ToolFinished("ses_1", "call_r34d", "read", pictures=(picture,))
    shown = Shown()
    reports = Reports()

    Hearing(Harness(makes=finished), reports, shown).heard(finished)

    assert shown.kept == [("ses_1", "call_r34d", 0, picture)]
    assert reports.reported == [
        ToolFinished(
            "ses_1",
            "call_r34d",
            "read",
            shown=(
                Attachment(
                    "call_r34d-0", "image/png", "shot.png", Path("/kept/call_r34d"), 3
                ),
            ),
        )
    ]

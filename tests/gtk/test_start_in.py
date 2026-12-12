"""An Entry point into a folder: another app opens the Harness on a new
Conversation whose Project is that folder, as Appearance does for a Skin."""

from __future__ import annotations

from pathlib import Path

from gi.repository import GLib

from tests.test_harness import HOME
from thoth.conversations import NotSent, Sent
from thoth.engine import Question

from .test_side_by_side import app, asked


def test_starting_in_a_folder_opens_a_new_conversation_there(tmp_path: Path) -> None:
    stand_in, _ = app()
    asked(stand_in, "make it calm")
    stand_in.start_in(tmp_path)
    assert stand_in.directory == tmp_path
    assert stand_in.session is None


def test_starting_in_a_folder_brings_the_drawer_out(tmp_path: Path) -> None:
    stand_in, _ = app()
    stand_in.placement.open = False
    stand_in.unread_sessions = frozenset()
    stand_in.start_in(tmp_path)
    assert stand_in.drawer_open is True


def test_a_folder_entry_point_may_bring_a_request_left_unsent(tmp_path: Path) -> None:
    """Nothing reaches a model that the person has not seen: the request waits
    in the input until they send it."""
    stand_in, _ = app()
    stand_in.start_in(tmp_path, "Convert this theme to my Theme's colours")
    assert stand_in.drawer.drafts == ["Convert this theme to my Theme's colours"]
    assert stand_in.session is None


def test_a_folder_given_before_the_engine_connects_starts_at_once(
    tmp_path: Path,
) -> None:
    """D-Bus starts the window for the Entry point before the Engine
    connects, and the Harness is there from the start to take it."""
    stand_in, _ = app()
    stand_in.start_in(tmp_path, "make it calm")
    assert stand_in.directory == tmp_path
    assert stand_in.drawer.drafts == ["make it calm"]


def test_an_entry_point_into_anything_but_a_folder_is_ignored(tmp_path: Path) -> None:
    """Any program on the session bus can call it, and a Project is a folder."""
    stand_in, _ = app()
    (tmp_path / "a-file").write_text("")
    for given in (Path("relative"), tmp_path / "missing", tmp_path / "a-file"):
        stand_in.start_in(given, "make it calm")
    assert stand_in.directory == HOME
    assert stand_in.drawer.drafts == []


def settle() -> None:
    """Run what the app left for the main loop."""
    context = GLib.MainContext.default()
    while context.iteration(False):
        pass


def test_a_request_given_while_a_question_is_on_its_way_waits_for_its_own(
    tmp_path: Path,
) -> None:
    """Until the Engine opens the busy Conversation's session it cannot be
    left, and the request would be written under the question sent."""
    stand_in, _ = app()
    stand_in.conversation.asked("make it calm")
    sending = stand_in.conversation
    stand_in.start_in(tmp_path, "Convert this theme")
    assert stand_in.conversation is sending
    assert stand_in.drawer.drafts == []
    turn = sending.turns[-1]
    sending.session, message = stand_in.harness.ask(None, Question("make it calm"))
    stand_in.conversation = sending
    report = Sent(turn, message)
    stand_in.live.opened(report)
    stand_in._asking_changed(report)
    settle()
    assert stand_in.conversation is not sending
    assert stand_in.directory == tmp_path
    assert stand_in.drawer.drafts == ["Convert this theme"]


def test_a_request_waiting_on_a_question_that_fails_to_send_starts(
    tmp_path: Path,
) -> None:
    stand_in, _ = app()
    stand_in.conversation.asked("make it calm")
    stand_in.start_in(tmp_path, "Convert this theme")
    report = NotSent(stand_in.conversation.turns[-1], "The Engine is not reachable")
    stand_in.live.opened(report)
    stand_in._asking_changed(report)
    assert stand_in.directory == tmp_path
    assert stand_in.drawer.drafts == ["Convert this theme"]


def test_an_entry_point_waits_for_the_next_question_after_creation_fails(
    tmp_path: Path,
) -> None:
    from osiris.platform import HttpError

    stand_in, engine = app()
    work = []
    stand_in.background = lambda job, done: work.append(lambda: done(job()))
    start = engine.start

    def fail_once(*args, **kwargs):
        engine.start = start
        raise HttpError(500, "busy")

    engine.start = fail_once
    stand_in.ask(Question("first"))
    original = stand_in.conversation
    stand_in.ask(Question("second"))
    stand_in.start_in(tmp_path, "a new request")
    work.pop(0)()

    assert stand_in.conversation is original
    while work:
        work.pop(0)()
    assert stand_in.backgrounded == {"ses_1": original}
    assert stand_in.directory == tmp_path
    assert stand_in.drawer.drafts == ["a new request"]

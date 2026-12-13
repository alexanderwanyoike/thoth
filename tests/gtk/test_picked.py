"""What the person picks in the message box reaches the Engine with the text,
however the message is sent."""

from __future__ import annotations

import threading

from tests.test_harness import asking_the_person
from thoth.engine import Question
from thoth.picker import Entry, Reference

from .test_side_by_side import app, asked

REVIEW = Reference(Entry("skill", "review", "review", ""), 0, 7)


def sent_off() -> None:
    """Questions go to the Engine on a thread of their own."""
    for thread in threading.enumerate():
        if thread is not threading.current_thread() and thread.daemon:
            thread.join(timeout=5)


def test_what_was_picked_goes_with_a_question() -> None:
    stand_in, engine = app()
    stand_in.ask(Question("/review the timer", (REVIEW,)))
    sent_off()
    assert engine.referenced == [("ses_1", (REVIEW,))]


def test_what_was_picked_goes_with_a_message_sent_while_osiris_works() -> None:
    stand_in, engine = app()
    asked(stand_in, "make it calm")
    stand_in.ask(Question("/review the timer", (REVIEW,)))
    assert engine.referenced == [("ses_1", (REVIEW,))]


def test_what_was_picked_goes_with_a_message_sent_now() -> None:
    stand_in, engine = app()
    asked(stand_in, "make it calm")
    stand_in.send_now(Question("/review the timer", (REVIEW,)))
    assert engine.referenced == [("ses_1", (REVIEW,))]


def test_the_picker_offers_the_projects_files_and_the_skills_there() -> None:
    from pathlib import Path
    from types import SimpleNamespace

    from tests.test_harness import GPT, HOME
    from thoth.harness import Harness

    project = HOME / "Code" / "timer"
    stand_in, engine = app()
    stand_in.harness = Harness(
        engine, directory=project, policy=asking_the_person(stand_in.log)
    )
    stand_in.harness.use_model(stand_in.session, GPT)
    stand_in.conversation.folder = project
    stand_in.programs = lambda: SimpleNamespace(files=lambda _name: [Path("README.md")])
    review = Entry("skill", "review", "review", "Review the changes")
    asked_in: list[Path] = []
    stand_in.client.skills = SimpleNamespace(
        offered=lambda directory: asked_in.append(directory) or [review]
    )
    stand_in.refresh_offers()
    readme = Entry("file", str(project / "README.md"), "README.md", "")
    assert stand_in.offered("@") == [readme]
    assert stand_in.offered("/") == [review]
    assert asked_in == [project]


def test_at_lists_the_selected_folder_even_outside_code(tmp_path) -> None:
    from types import SimpleNamespace

    from osiris.platform import SubprocessRunner

    from thoth.conversations import WorkspaceReads
    from thoth.conversations.adapters.project_files import ProjectFiles

    stand_in, _ = app()
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "journal.txt").touch()
    (folder / "node_modules").mkdir()
    (folder / "node_modules/library.js").touch()
    stand_in.conversation.folder = folder
    stand_in.client.workspace = WorkspaceReads(
        SimpleNamespace(
            home=tmp_path,
            project_files=ProjectFiles(SubprocessRunner(), tmp_path).files,
        )
    )
    stand_in.client.skills = SimpleNamespace(offered=lambda _: [])
    stand_in.refresh_offers()
    assert stand_in.offered("@") == [
        Entry("file", str(folder / "journal.txt"), "journal.txt", "")
    ]
    assert stand_in.problem is None

    stand_in.background = lambda *_: None
    stand_in.conversation.folder = tmp_path / "other" / "notes"
    stand_in.refresh_offers()
    assert stand_in.offered("@") == []


def test_fresh_offers_reach_a_picker_already_open() -> None:
    from types import SimpleNamespace

    stand_in, _engine = app()
    stand_in.programs = lambda: SimpleNamespace(files=lambda _name: [])
    stand_in.client.skills = SimpleNamespace(offered=lambda _directory: [])
    stand_in.refresh_offers()
    assert stand_in.drawer.picker_refreshes == 1


def test_at_offers_the_projects_files_then_its_servers_and_their_resources() -> None:
    from pathlib import Path
    from types import SimpleNamespace

    from tests.test_harness import GPT, HOME
    from thoth.harness import Harness

    project = HOME / "Code" / "timer"
    stand_in, engine = app()
    stand_in.harness = Harness(
        engine, directory=project, policy=asking_the_person(stand_in.log)
    )
    stand_in.harness.use_model(stand_in.session, GPT)
    stand_in.conversation.folder = project
    stand_in.programs = lambda: SimpleNamespace(files=lambda _name: [Path("README.md")])
    stand_in.client.skills = SimpleNamespace(offered=lambda _: [])
    home = Entry("resource", "wiki://home", "Home", "wiki")
    wiki = Entry("connector", "wiki", "wiki", "")
    stand_in.client.connectors = SimpleNamespace(offered=lambda _: [wiki, home])
    stand_in.refresh_offers()
    assert [entry.label for entry in stand_in.offered("@")] == [
        "README.md",
        "wiki",
        "Home",
    ]


def test_the_picker_uses_the_skills_the_client_offers() -> None:
    from types import SimpleNamespace

    stand_in, _engine = app()
    stand_in.programs = lambda: SimpleNamespace(files=lambda _name: [])
    review = Entry("skill", "review", "review", "Review a change")
    stand_in.client.skills = SimpleNamespace(offered=lambda _: [review])
    stand_in.refresh_offers()
    assert stand_in.offered("/") == [review]


def test_offers_gathered_for_a_folder_left_meanwhile_are_dropped() -> None:
    """The person moved to another Conversation while they were gathered."""
    from types import SimpleNamespace

    from tests.test_harness import GPT, HOME
    from thoth.harness import Harness

    stand_in, engine = app()
    later: list[tuple[object, object]] = []
    stand_in.background = lambda work, done: later.append((work, done))
    review = Entry("skill", "review", "review", "")
    stand_in.programs = lambda: SimpleNamespace(files=lambda _name: [])
    stand_in.client.skills = SimpleNamespace(offered=lambda _directory: [review])
    stand_in.refresh_offers()
    stand_in.harness = Harness(
        engine,
        directory=HOME / "Code" / "notes",
        policy=asking_the_person(stand_in.log),
    )
    stand_in.harness.use_model(stand_in.session, GPT)
    stand_in.conversation.folder = HOME / "Code" / "notes"
    ((work, done),) = later
    done(work())
    assert stand_in.offered("/") == []
    assert stand_in.drawer.picker_refreshes == 0

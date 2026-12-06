"""The Harness quits onto upgraded code only when nothing is under way, so
D-Bus starts the new code on the next Super+A."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from osiris.platform import FakeFileSystem

from thoth.bootstrap.main import watched_upgrades
from thoth.conversations import Conversation
from thoth.ui.program_cards import ProgramCards
from thoth.ui.upgrade_restart import UpgradeRestart

OSIRIS = Path("/usr/share/osiris/setup-ran")
THOTH = Path("/usr/share/thoth/setup-ran")


def harness(upgraded: bool, marker: Path = OSIRIS, **state: object) -> SimpleNamespace:
    files = FakeFileSystem()
    app = SimpleNamespace(
        drawer_open=False,
        conversation=Conversation(),
        backgrounded={},
        client=SimpleNamespace(programs=SimpleNamespace(any_busy=lambda: False)),
        upgrades=watched_upgrades(files),
        quits=0,
    )
    app.quit = lambda: setattr(app, "quits", app.quits + 1)
    for name, value in state.items():
        setattr(app, name, value)
    if upgraded:
        files.write(marker, "0.1.0 2\n")
    return app


@pytest.mark.parametrize("marker", [OSIRIS, THOTH])
def test_an_upgraded_harness_put_away_quits(marker: Path) -> None:
    app = harness(upgraded=True, marker=marker)
    # GLib.SOURCE_REMOVE: the timer stops once Thoth quits.
    assert UpgradeRestart(app, app.upgrades).check() is False
    assert app.quits == 1


def test_an_upgraded_harness_waits_while_the_drawer_is_open() -> None:
    app = harness(upgraded=True, drawer_open=True)
    UpgradeRestart(app, app.upgrades).check()
    assert app.quits == 0


def test_an_upgraded_harness_waits_while_an_answer_is_coming() -> None:
    asking = Conversation()
    asking.asked("build me a timer")
    app = harness(upgraded=True, conversation=asking)
    UpgradeRestart(app, app.upgrades).check()
    assert app.quits == 0


def test_an_upgraded_harness_waits_while_a_conversation_off_screen_is_answered() -> (
    None
):
    asking = Conversation()
    asking.asked("build me a timer")
    app = harness(upgraded=True, backgrounded={"ses_1": asking})
    UpgradeRestart(app, app.upgrades).check()
    assert app.quits == 0


def test_an_upgraded_harness_waits_while_a_program_builds() -> None:
    app = harness(
        upgraded=True,
        client=SimpleNamespace(programs=SimpleNamespace(any_busy=lambda: True)),
    )
    UpgradeRestart(app, app.upgrades).check()
    assert app.quits == 0


def test_a_harness_not_upgraded_keeps_running() -> None:
    app = harness(upgraded=False)
    # GLib.SOURCE_CONTINUE: the timer looks again later.
    assert UpgradeRestart(app, app.upgrades).check() is True
    assert app.quits == 0


@pytest.mark.parametrize(
    ("fix_request", "asked"), [(None, []), ("Please fix it.", ["Please fix it."])]
)
def test_the_window_asks_to_fix_a_program_only_when_there_is_a_request(
    fix_request: str | None, asked: list[str]
) -> None:
    """A stale Fix button reaches a Program with no problem, and then the use
    case gives no request."""
    sent: list[str] = []
    app = SimpleNamespace(
        programs=lambda: SimpleNamespace(label_of=lambda _name: "Timer"),
        program_jobs=SimpleNamespace(fix=lambda _name, _label: fix_request),
        ask=sent.append,
    )

    ProgramCards(
        app.program_jobs,
        host=SimpleNamespace(
            programs=app.programs, window=lambda: None, launcher=SimpleNamespace()
        ),
        background=lambda _work, _done: None,
        ask=app.ask,
    ).fix_program("timer")

    assert sent == asked

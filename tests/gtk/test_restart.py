"""The idle Screen replaces its interpreter when an upgrade is ready."""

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
        local_work_pending=False,
        service_reached=False,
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
    restart = UpgradeRestart(app, app.upgrades)
    assert restart.check() is False
    assert restart.restarting
    assert app.quits == 1


def test_an_upgraded_screen_waits_while_the_old_service_still_takes_it() -> None:
    """Restarted first, the Screen meets the old service with a new protocol
    and cannot answer the card that keeps the old service from restarting."""
    app = harness(upgraded=True, service_reached=True)
    UpgradeRestart(app, app.upgrades).check()
    assert app.quits == 0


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


def test_an_idle_screen_restarts_while_the_service_keeps_an_answer() -> None:
    asking = Conversation()
    asking.asked("build me a timer")
    app = harness(upgraded=True, backgrounded={"ses_1": asking})
    UpgradeRestart(app, app.upgrades).check()
    assert app.quits == 1


def test_an_idle_screen_restarts_while_a_program_builds() -> None:
    app = harness(
        upgraded=True,
        client=SimpleNamespace(programs=SimpleNamespace(any_busy=lambda: True)),
    )
    UpgradeRestart(app, app.upgrades).check()
    assert app.quits == 1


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


def test_window_entrypoint_starts_service_before_running_and_reloads_after_upgrade(
    monkeypatch,
):
    from osiris.platform import FakeRunner

    from thoth.bootstrap import main

    runner = FakeRunner()
    seen = []

    def build(*_):
        assert runner.commands == ["systemctl --user start thoth.service"]
        return SimpleNamespace(
            run=lambda arguments: seen.append(arguments) or 0,
            upgrade_restart=SimpleNamespace(restarting=True),
        )

    monkeypatch.setattr(main, "build", build)
    monkeypatch.setattr(main, "SubprocessRunner", lambda *_args, **_kwargs: runner)
    monkeypatch.setattr(main, "restart_screen", seen.append)
    monkeypatch.setattr(
        main.sys, "argv", ["screen.py", "--login", "--gapplication-service"]
    )
    assert main.main() == 0
    assert seen == [["screen.py", "--gapplication-service"], "screen.py"]


def test_an_upgrade_waits_for_local_screen_work_to_finish():
    from threading import Event

    from tests.gtk.conftest import settle
    from tests.gtk.test_engine_link import FakeConnection, given
    from thoth.ui.app import Application
    from thoth.way_in import EngineState

    app = Application(given(connection=FakeConnection()))
    # The service has moved on to the new code, so only local work holds on.
    app.client.engine.state = lambda: EngineState(
        False, "Osiris is restarting", None, service_reached=False
    )
    release = Event()
    quits = []
    app.quit = lambda: quits.append(True)
    restart = UpgradeRestart(
        app, [SimpleNamespace(restart_due=lambda *, in_use: not in_use)]
    )
    app.background(release.wait, lambda _: None)
    try:
        assert restart.check()
        assert quits == []
    finally:
        release.set()
    assert settle(lambda: not app.local_work_pending)
    assert not restart.check()
    assert quits == [True]

import sys
from dataclasses import replace
from types import SimpleNamespace

from gi.repository import Gdk, Gtk
from osiris.platform import FakeFileSystem, FakeIdentity, SubprocessRunner

from tests.gtk.conftest import find, now, texts
from tests.gtk.test_admin_requests import SUDO_LINE
from tests.gtk.test_drawer import drawer
from thoth.bootstrap.main import build
from thoth.permissions import request_of
from thoth.ui.admin_cards import AdminCards
from thoth.ui.entry_points import EntryPoints
from thoth.way_in.socket_client import SocketClient


def test_bootstrap_gives_the_window_only_the_socket_client(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    app = build(FakeFileSystem(), FakeIdentity(home=tmp_path / "home"))
    assert isinstance(app.client, SocketClient)
    assert app.client._rpc._path == tmp_path / "osiris" / "harness" / "box.sock"
    assert app.get_application_id() == "dev.osiris.Harness.Screen"
    assert not hasattr(app, "_admin_method")
    assert app.directory == tmp_path / "home"


def test_open_action_waits_for_the_service_to_be_reachable():
    seen = []
    host = SimpleNamespace(
        drawer_open=False,
        summon=lambda: seen.append("summon"),
        service_reached=False,
        open_past=seen.append,
    )
    points = EntryPoints(host)
    points.open_conversation("ses_1")
    assert seen == ["summon"]
    host.service_reached = True
    points.start_waiting()
    assert seen == ["summon", "ses_1"]


def test_offline_composer_keeps_the_question_draft():
    window, _ = drawer()
    window.app.service_reached = False
    window.refresh()
    window.entry.get_buffer().set_text("Keep this draft")
    assert not window.composer.send.get_sensitive()
    assert not window.composer.model_menu.get_sensitive()
    assert not window.composer.allow_everything.get_sensitive()
    window.composer._composer_key(None, Gdk.KEY_Return, 0, Gdk.ModifierType(0))
    window.composer._send_or_stop(window.composer.send)
    window.composer._cut_in(window.composer.send_now)
    assert window.entry.get_buffer().get_char_count() == len("Keep this draft")
    assert window.app.asked == []


def test_cold_screen_draws_an_admin_card_from_a_snapshot_and_reuses_it():
    clock = [100.0]
    answered = []
    client = SimpleNamespace(
        answer_admin=lambda session, password, _request: answered.append(
            (session, password)
        ),
        expire_admin=lambda _session: False,
    )
    host = SimpleNamespace(background=now, refresh=lambda: None, service_reached=True)
    cards = AdminCards(host, client, clock=lambda: clock[0])
    request = replace(request_of(SUDO_LINE), expires_at=390.0, request_id="fixture")
    try:
        card = cards.card(request, session="ses_1")
        assert "Expires in 5 min" in texts(card)
        assert card is cards.card(replace(request), session="ses_1")
        find(card, Gtk.PasswordEntry).set_text("synthetic")
        find(card, Gtk.Button, "Allow").emit("clicked")
        assert answered == [("ses_1", "synthetic")]
        find(card, Gtk.PasswordEntry).set_text("old")
        replacement = cards.card(replace(request, expires_at=400.0), session="ses_1")
        assert replacement is not card
        assert find(card, Gtk.PasswordEntry).get_text() == ""
        find(card, Gtk.Button, "Deny").emit("clicked")
        assert answered == [("ses_1", "synthetic")]
    finally:
        cards.clear()


def test_window_process_has_no_engine_connector_and_displays_offline_footer(tmp_path):
    runner = SubprocessRunner(sink=lambda _: None)
    assert (
        runner.capture(
            "dbus-run-session",
            "--",
            sys.executable,
            "-m",
            "tests.screen_bootstrap_fixture",
            str(tmp_path),
        )
        == "The real Screen remained usable without the service or Engine credentials."
    )


def test_real_screen_footer_reports_mismatch_and_recovers_the_cold_card(tmp_path):
    runner = SubprocessRunner(sink=lambda _: None)
    assert (
        runner.capture(
            "dbus-run-session",
            "--",
            sys.executable,
            "-m",
            "tests.screen_bootstrap_fixture",
            str(tmp_path),
            "online",
        )
        == "The real Screen recovered from a version mismatch and drew the saved card."
    )


def test_disconnecting_the_screen_discards_a_typed_admin_password(
    tmp_path, monkeypatch
):
    from thoth.way_in.engine_state import EngineState

    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    app = build(FakeFileSystem(), FakeIdentity(home=tmp_path))
    request = replace(request_of(SUDO_LINE), expires_at=10**12)
    card = app.admin_cards.card(request, session="ses_1")
    find(card, Gtk.PasswordEntry).set_text("synthetic")
    app._transport_changed(EngineState(False, "Lost", None, service_reached=False))
    assert app.admin_cards.shown == {}
    assert find(card, Gtk.PasswordEntry).get_text() == ""


def test_auto_mode_does_not_send_while_the_service_is_absent():
    from tests.gtk.test_engine_link import FakeConnection, fake_client, given
    from thoth.ui.app import Application
    from thoth.way_in.engine_state import EngineState

    state = EngineState(False, "Lost", None, service_reached=False)
    attempted = []
    app = Application(
        given(
            connection=FakeConnection(),
            client=fake_client(
                engine=SimpleNamespace(state=lambda: state, subscribe=lambda *_: None),
                auto_mode=SimpleNamespace(set=lambda **kw: attempted.append(kw)),
            ),
        )
    )
    app.set_auto_mode(True)
    assert attempted == []

    def gone(**_):
        raise ConnectionError("Lost during request")

    app.client.auto_mode.set = gone
    app.drawer = SimpleNamespace(refresh=lambda: None)
    failures = []
    app._failed = failures.append
    app.background = now
    state = EngineState(True, "", 42)
    app.set_auto_mode(True)
    assert str(failures[0]) == "Lost during request"


def test_cold_open_retries_when_service_reaches_the_screen_before_engine():
    from thoth.ui.engine_events import EngineEvents
    from thoth.way_in.engine_state import EngineState

    calls = []
    host = SimpleNamespace(
        clear_problem=lambda: None,
        refresh=lambda: None,
        start_waiting=lambda: calls.append("open"),
        refresh_offers=lambda: calls.append("offers"),
        load_history=lambda: calls.append("history"),
    )
    EngineEvents(host).changed(
        EngineState(False, "Engine unavailable", None, service_reached=True)
    )
    assert calls == ["open"]


def test_admin_answer_stays_pending_through_redraw_and_retries_after_failure():
    waiting = []
    host = SimpleNamespace(
        background=lambda work, done: waiting.append((work, done)),
        refresh=lambda: None,
        service_reached=True,
    )

    def refused(*_):
        raise ConnectionError("Service unavailable")

    cards = AdminCards(host, SimpleNamespace(answer_admin=refused), clock=lambda: 100.0)
    request = replace(request_of(SUDO_LINE), expires_at=390.0, request_id="fixture")
    try:
        card = cards.card(request, session="ses_1")
        find(card, Gtk.PasswordEntry).set_text("synthetic")
        find(card, Gtk.Button, "Allow").emit("clicked")
        assert not card.get_sensitive()
        find(card, Gtk.Button, "Deny").emit("clicked")
        assert len(waiting) == 1
        assert not cards.card(replace(request), session="ses_1").get_sensitive()
        work, done = waiting.pop()
        done(work())
        assert card.get_sensitive()
        assert find(card, Gtk.PasswordEntry).get_text() == ""
    finally:
        cards.clear()


def test_an_admin_answered_elsewhere_reports_the_conflict_after_it_closes():
    from thoth.way_in import CardAnswerConflict

    waiting = []
    messages = []
    host = SimpleNamespace(
        background=lambda work, done: waiting.append((work, done)),
        refresh=lambda: None,
        service_reached=True,
        show_card_problem=lambda session, message: messages.append((session, message)),
    )

    def refused(*_):
        return CardAnswerConflict("answered on another screen")

    cards = AdminCards(host, SimpleNamespace(answer_admin=refused), clock=lambda: 100.0)
    request = replace(request_of(SUDO_LINE), expires_at=390.0, request_id="id")
    cards.card(request, session="ses_1")
    cards.answer("ses_1", None)
    cards.clear()
    work, done = waiting.pop()
    done(work())
    assert messages == [("ses_1", "answered on another screen")]

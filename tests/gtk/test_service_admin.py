"""The service's admin cards over its local Way in."""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import get_ident
from types import SimpleNamespace

from gi.repository import GLib
from osiris.platform import FakeFileSystem

from tests.gtk.test_admin_requests import COMMAND, ME, PROCESSES, Bus, Call, Harness
from tests.gtk.test_socket_areas import fake_service
from tests.gtk.test_socket_transport import pump_until
from thoth.bootstrap.admin_lifecycle import AdminLifecycle
from thoth.bootstrap.admin_object import AdminObject
from thoth.conversations import AdminClosed, AdminOpened, LiveConversations
from thoth.glib_loop import MainLoopReports, on_main_loop
from thoth.log import LOG_FILE, HarnessLog
from thoth.permissions import EXPIRED, INTERFACE, OBJECT_PATH, AdminRequests
from thoth.way_in import CardAnswerConflict
from thoth.way_in.admin_ingress import AdminIngress
from thoth.way_in.in_process_cards import InProcessCards
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.socket_client import SocketClient
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_server import SocketServer


def admin_service(clock):
    service, _ = fake_service()
    talk = service.conversation("ses_1")
    files = FakeFileSystem()
    path = Path("/home/tester") / LOG_FILE
    log = HarnessLog(files, path)
    requests = AdminRequests(PROCESSES, Harness("ses_1"), log, uid=ME, clock=clock)
    reports = MainLoopReports()
    live = LiveConversations()
    live.keep("ses_1", talk)
    reports.subscribe(live.apply)
    service.subscribe_changes = reports.subscribe
    service.cards = InProcessCards(
        SimpleNamespace(), SimpleNamespace(), requests, lambda _: None, reports.deliver
    )
    opened, call = [], Call()
    owner = get_ident()
    allow = call.allow

    def allowed(password):
        assert get_ident() == owner
        allow(password)

    call.allow = allowed
    lifecycle = AdminLifecycle(service, opened.append)
    admin = AdminObject(
        AdminIngress(requests, reports.deliver),
        lambda _: call,
        lambda: 50,
        lambda session: live.get(session) is not None,
    )
    return SimpleNamespace(
        service=service,
        admin=admin,
        call=call,
        opened=opened,
        talk=talk,
        lifecycle=lifecycle,
        files=files,
        log_path=path,
    )


def request(state):
    state.admin.method_call(
        Bus(300),
        ":1.42",
        OBJECT_PATH,
        INTERFACE,
        "Ask",
        GLib.Variant("(ass)", (COMMAND, "[sudo] password: ")),
        object(),
    )


def test_fake_helper_receives_password_once_from_the_box_socket(tmp_path):
    state = admin_service(lambda: 100.0)
    path = tmp_path / "box.sock"
    dispatch = SocketDispatch(
        state.service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, session, visible: state.service.screen.show(
            session, visible=visible
        ),
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    client = SocketClient(path, on_main_loop, home=tmp_path)
    changes = []
    client.subscribe_changes(changes.append)
    try:
        with ThreadPoolExecutor(max_workers=1) as worker:
            start = worker.submit(client.engine.start)
            assert pump_until(start.done)
            start.result()
            shown = worker.submit(client.screen.show, "ses_1", visible=True)
            assert pump_until(shown.done)
            shown.result()
            request(state)
            assert pump_until(
                lambda: any(isinstance(change, AdminOpened) for change in changes)
            )
            card = next(change for change in changes if isinstance(change, AdminOpened))
            assert card.request.expires_at == 390.0
            assert state.opened == ["ses_1"]
            given = worker.submit(
                client.cards.answer_admin,
                "ses_1",
                "synthetic-test-password",
                card.request.request_id,
            )
            assert pump_until(given.done)
            given.result()
            repeated = worker.submit(
                client.cards.answer_admin, "ses_1", "duplicate", card.request.request_id
            )
            assert pump_until(repeated.done)
            assert repeated.result() == CardAnswerConflict("answered on another screen")
            assert state.call.allowed == ["synthetic-test-password"]
            assert pump_until(
                lambda: any(isinstance(change, AdminClosed) for change in changes)
            )
            assert state.talk.turns[-1].admin is None
            assert "synthetic-test-password" not in state.files.read(state.log_path)
            assert "synthetic-test-password" not in repr(changes)
    finally:
        client.close()
        server.close()
        state.lifecycle.close()


def test_admin_card_expires_even_with_no_screen(monkeypatch):
    now = [100.0]
    callbacks = []
    add = GLib.timeout_add_seconds

    def timer(_seconds, callback):
        callbacks.append(callback)
        return add(3600, lambda: False)

    monkeypatch.setattr(GLib, "timeout_add_seconds", timer)
    state = admin_service(lambda: now[0])
    try:
        request(state)
        assert state.talk.turns[-1].admin is not None
        assert callbacks[0]()
        now[0] = 390.0
        assert not callbacks[0]()
        assert state.call.refused == [EXPIRED]
        assert state.talk.turns[-1].admin is None
    finally:
        state.lifecycle.close()


def test_service_owns_admin_name_and_forwards_desktop_actions():
    from thoth.bootstrap.desktop_bus import SCREEN_BUS, SCREEN_PATH, DesktopBus
    from thoth.permissions import BUS_NAME

    calls = []
    actions = {}

    connection = SimpleNamespace(
        register_object=lambda path, info, callback, *_: (
            calls.append((path, info.name, callback)) or 2
        ),
        unregister_object=lambda identifier: calls.append(("unregister", identifier)),
    )
    application = SimpleNamespace(
        add_action=lambda action: actions.update({action.get_name(): action}),
        connect=lambda *_: None,
        register=lambda _: True,
        get_is_remote=lambda: False,
        get_dbus_connection=lambda: connection,
        activate_action=lambda name, target: actions[name].activate(target),
        get_application_id=lambda: BUS_NAME,
    )

    forwarded = []

    def screen_of(bus, name, path):
        assert bus is connection
        assert (name, path) == (SCREEN_BUS, SCREEN_PATH)
        return SimpleNamespace(
            activate_action=lambda action, target: forwarded.append(
                (action, target.unpack())
            )
        )

    admin = SimpleNamespace(method_call=lambda *_: None)
    desktop = DesktopBus(application, admin, screen_of=screen_of)
    try:
        assert calls == [(OBJECT_PATH, INTERFACE, admin.method_call)]
        desktop.open("ses_1")
        assert forwarded == [("open-conversation", "ses_1")]
        assert set(actions) == {
            "show",
            "open-conversation",
            "new-conversation-in",
            "new-conversation-in-with",
        }
    finally:
        desktop.close()
    assert calls[-1] == ("unregister", 2)


def test_public_desktop_action_crosses_a_real_session_bus_without_gtk():
    import sys

    from osiris.platform import SubprocessRunner

    runner = SubprocessRunner(sink=lambda _: None)
    assert (
        runner.capture(
            "dbus-run-session", "--", sys.executable, "-m", "tests.service_bus_fixture"
        )
        == "The public action reached the Screen without GTK."
    )

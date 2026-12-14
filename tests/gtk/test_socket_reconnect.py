import os
from concurrent.futures import ThreadPoolExecutor
from threading import Thread

import pytest

from tests.gtk.test_socket_areas import SETTINGS, fake_service
from tests.gtk.test_socket_transport import pump_until
from thoth.conversations import WorkspaceLocation
from thoth.engine import EngineNotFound
from thoth.glib_loop import on_main_loop
from thoth.programs import ProgramState
from thoth.settings import Models
from thoth.way_in.peer_lifecycle import PeerLifecycle
from thoth.way_in.socket_client import SocketClient
from thoth.way_in.socket_dispatch import SocketDispatch
from thoth.way_in.socket_server import SocketServer


def serve(path, service):
    dispatch = SocketDispatch(
        service,
        lambda method, params, scope: server.notify(method, params, scope=scope),
        presence=lambda _screen, session, visible: service.screen.show(
            session, visible=visible
        ),
    )
    server = SocketServer(
        path,
        os.getuid(),
        dispatch.call,
        lifecycle=PeerLifecycle(dispatch.connected, dispatch.disconnected),
    )
    return server


def call_from_screen(work, *args, **kwargs):
    with ThreadPoolExecutor(max_workers=1) as worker:
        result = worker.submit(work, *args, **kwargs)
        assert pump_until(result.done)
        return result.result()


def test_screen_recovers_when_the_service_starts_and_restarts(tmp_path):
    path = tmp_path / "box.sock"
    client = SocketClient(path, on_main_loop, reconnect=True, home=tmp_path)
    listener = Thread(target=client.engine.start, daemon=True)
    listener.start()
    server = None
    try:
        assert pump_until(
            lambda: client.engine.state().problem == "Thoth is not reachable"
        )
        assert not client.engine.state().service_reached
        service, _ = fake_service()
        server = serve(path, service)
        assert pump_until(
            lambda: (
                client.engine.state().service_reached
                and client.engine.state().connected
            )
        )
        assert call_from_screen(client.accounts.settings) == SETTINGS
        assert call_from_screen(client.screen.show, "ses_1", visible=True)
        server.close()
        server = None
        assert pump_until(lambda: not client.engine.state().service_reached)
        assert client.accounts.settings() == SETTINGS
        new, calls = fake_service()
        new.conversation("ses_1").turns[-1].answer = "updated while the Screen was away"
        server = serve(path, new)
        assert pump_until(lambda: client.engine.state().connected)
        talk = client.conversation("ses_1")
        assert talk.turns[-1].answer == "updated while the Screen was away"
        assert ("screen", "show", ("ses_1", True)) in calls
    finally:
        client.close()
        if server is not None:
            server.close()
        listener.join(timeout=3)
    assert not listener.is_alive()


def test_a_version_mismatch_reports_restart_and_tries_again(tmp_path, monkeypatch):
    from thoth.way_in import rpc_client

    path = tmp_path / "box.sock"
    service, _ = fake_service()
    server = serve(path, service)
    client = SocketClient(path, on_main_loop, reconnect=True, home=tmp_path)
    current = rpc_client.VERSION
    monkeypatch.setattr(rpc_client, "VERSION", 999)
    listener = Thread(target=client.engine.start, daemon=True)
    listener.start()
    try:
        assert pump_until(
            lambda: client.engine.state().problem == "Osiris is restarting"
        )
        assert not client.engine.state().service_reached
        monkeypatch.setattr(rpc_client, "VERSION", current)
        assert pump_until(lambda: client.engine.state().connected)
    finally:
        client.close()
        server.close()
        listener.join(timeout=3)


def test_an_unexpected_error_does_not_end_the_screens_reconnecting(tmp_path):
    """A bad reply once must not leave the window never reconnecting."""
    path = tmp_path / "box.sock"
    service, _ = fake_service()
    server = serve(path, service)
    client = SocketClient(path, on_main_loop, reconnect=True, home=tmp_path)
    failures = [ValueError("a reply the Screen could not read")]

    def flaky():
        if failures:
            raise failures.pop()

    client.engine._on_ready = flaky
    listener = Thread(target=client.engine.start, daemon=True)
    listener.start()
    try:
        assert pump_until(lambda: client.engine.state().connected)
        assert not failures
    finally:
        client.close()
        server.close()
        listener.join(timeout=3)


def test_an_error_that_keeps_coming_back_is_written_once(tmp_path, capsys, monkeypatch):
    """Each attempt runs every second; the same traceback each time floods
    the journal."""
    from thoth.way_in import socket_engine

    monkeypatch.setattr(socket_engine, "RETRY_SECONDS", 0.01)
    path = tmp_path / "box.sock"
    service, _ = fake_service()
    server = serve(path, service)
    client = SocketClient(path, on_main_loop, reconnect=True, home=tmp_path)
    failures = [ValueError("the same unreadable reply") for _ in range(3)]

    def flaky():
        if failures:
            raise failures.pop()

    client.engine._on_ready = flaky
    listener = Thread(target=client.engine.start, daemon=True)
    listener.start()
    try:
        assert pump_until(lambda: client.engine.state().connected)
        assert capsys.readouterr().err.count("the same unreadable reply") == 1
    finally:
        client.close()
        server.close()
        listener.join(timeout=3)


def test_an_error_after_a_good_connection_is_written_again(
    tmp_path, capsys, monkeypatch
):
    from thoth.way_in import socket_engine

    monkeypatch.setattr(socket_engine, "RETRY_SECONDS", 0.01)
    path = tmp_path / "box.sock"
    service, _ = fake_service()
    server = serve(path, service)
    client = SocketClient(path, on_main_loop, reconnect=True, home=tmp_path)
    failures = [ValueError("an unreadable reply")]

    def flaky():
        if failures:
            raise failures.pop()

    client.engine._on_ready = flaky
    listener = Thread(target=client.engine.start, daemon=True)
    listener.start()
    try:
        assert pump_until(lambda: client.engine.state().connected)
        failures.append(ValueError("an unreadable reply"))
        server.close()
        assert pump_until(lambda: not client.engine.state().service_reached)
        server = serve(path, service)
        assert pump_until(lambda: client.engine.state().connected)
        assert capsys.readouterr().err.count("an unreadable reply") == 2
    finally:
        client.close()
        server.close()
        listener.join(timeout=3)


def test_absent_service_has_safe_screen_reads_but_does_not_accept_actions(tmp_path):
    client = SocketClient(tmp_path / "absent.sock", on_main_loop, home=tmp_path)
    assert client.accounts.settings() == Models(None, None)
    assert client.workspace.location(None, None) == WorkspaceLocation(tmp_path, "")
    assert client.workspace.programs() == []
    assert client.programs.state("timer") == ProgramState()
    assert not client.programs.any_busy()
    assert client.screen.live() == {}
    assert client.screen.unread() == frozenset()
    assert not client.screen.show(None, visible=False)
    assert client.conversation("missing") is None
    assert client.history_statuses() == {}
    assert not client.auto_mode.enabled()
    assert client.skills.decided("missing") is None
    with pytest.raises(ConnectionError, match="Thoth is not reachable"):
        client.cards.answer_admin("ses_1", "fake", "request")


def test_screen_refreshes_after_the_service_finishes_engine_recovery(tmp_path):
    from thoth.way_in.engine_state import EngineState

    path = tmp_path / "box.sock"
    service, _ = fake_service()
    live = {}
    service.screen.live = lambda: live
    state = EngineState(False, "Starting the Engine...", None, starting=True)
    service.engine.state = lambda: state
    server = serve(path, service)
    client = SocketClient(path, on_main_loop, reconnect=True, home=tmp_path)
    listener = Thread(target=client.engine.start, daemon=True)
    listener.start()
    try:
        assert pump_until(lambda: client.engine.state().service_reached)
        assert not client.engine.state().connected
        talk = service.conversation("ses_1")
        talk.turns[-1].answer = "recovered"
        live["ses_1"] = talk
        state = EngineState(True, "", 42)
        for notify in service.engine.subscribers:
            notify(state)
        assert pump_until(lambda: client.engine.state().connected)
        assert client._history._view.get("ses_1").turns[-1].answer == "recovered"
    finally:
        client.close()
        server.close()
        listener.join(timeout=3)


@pytest.mark.parametrize("failed", ("screen.live", "screen.show"))
def test_resync_does_not_claim_success_on_a_timed_out_read_or_presence(failed):
    from types import SimpleNamespace

    from thoth.way_in.conversations_view import ConversationsView
    from thoth.way_in.socket_history import SocketHistory
    from thoth.way_in.wire_value import encode_value

    def call(method, _params, *, timeout):
        if method == failed:
            raise TimeoutError("timed out")
        return encode_value({})

    history = SocketHistory(
        SimpleNamespace(call=call), ConversationsView(lambda work: work())
    )
    with pytest.raises(TimeoutError, match="timed out"):
        history.resync()


def test_reconnecting_screen_removes_its_deleted_conversation(tmp_path):
    path = tmp_path / "box.sock"
    service, _ = fake_service()
    server = serve(path, service)
    client = SocketClient(path, on_main_loop, reconnect=True, home=tmp_path)
    listener = Thread(target=client.engine.start, daemon=True)
    listener.start()
    removed = []
    client.subscribe_changes(
        lambda change: (
            removed.append(change) if getattr(change, "removed", False) else None
        )
    )
    try:
        assert pump_until(lambda: client.engine.state().connected)
        call_from_screen(client.screen.show, "ses_1", visible=True)
        assert call_from_screen(client.conversation, "ses_1") is not None
        server.close()
        assert pump_until(lambda: not client.engine.state().service_reached)
        new, _ = fake_service()
        new.conversation = lambda _: None
        new.screen.live = dict

        def gone(_session):
            raise EngineNotFound("HTTP 404: deleted while the Screen was away")

        new.open_past = gone
        server = serve(path, new)
        assert pump_until(lambda: client.engine.state().connected)
        assert pump_until(lambda: bool(removed))
        assert call_from_screen(client.conversation, "ses_1") is None
    finally:
        client.close()
        server.close()
        listener.join(timeout=3)

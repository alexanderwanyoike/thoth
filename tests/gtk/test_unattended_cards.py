import sys
from concurrent.futures import ThreadPoolExecutor

import pytest
from osiris.platform import SubprocessRunner

from tests.gtk.test_background_service import wait_for
from thoth.permissions import Answer
from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.wire_value import arguments, decode_value


@pytest.mark.parametrize("card", ["approval", "form"])
@pytest.mark.parametrize("restarted", [False, True])
def test_a_card_waits_without_a_screen_and_survives_service_restart(
    tmp_path, card, restarted
):
    path = tmp_path / "box.sock"
    runner = SubprocessRunner(sink=lambda _: None)
    reports = []
    rpc = RpcClient(path, lambda method, data: reports.append((method, data)))
    with ThreadPoolExecutor(max_workers=1) as worker:
        service = start(worker, runner, tmp_path, card, "raise")
        try:
            assert wait_for(lambda: (tmp_path / "raised").exists())
            assert (tmp_path / "pending").exists()
            if restarted:
                stop(tmp_path, service)
                assert (tmp_path / "pending").exists()
                service = start(worker, runner, tmp_path, card, "restore")
            rpc.start()
            assert wait_for(
                lambda: decode_value(rpc.call("engine.state", arguments())).connected
            )
            rpc.call("screen.show", arguments("ses_prior", True))
            assert wait_for(lambda: any(method == "Snapshot" for method, _ in reports))
            snapshot = next(
                data["snapshot"] for method, data in reports if method == "Snapshot"
            )
            assert snapshot["turns"][-1]["cards"][card] is not None
            if card == "approval":
                rpc.call(
                    "cards.answer_approval",
                    arguments("ses_prior", "request", Answer.ONCE, ""),
                )
            else:
                rpc.call(
                    "cards.answer_form",
                    arguments("ses_prior", "request", {"name": "Timer"}),
                )
            assert wait_for(lambda: (tmp_path / "answered").exists())
            assert wait_for(
                lambda: any(
                    method == "Changed"
                    and data["snapshot"] is not None
                    and data["snapshot"]["turns"][-1]["state"] == "done"
                    and "Continued after the card."
                    in data["snapshot"]["turns"][-1]["answer"]
                    for method, data in reports
                )
            )
        finally:
            rpc.close()
            stop(tmp_path, service)


def start(worker, runner, root, card, stage):
    future = worker.submit(
        runner.capture,
        sys.executable,
        "-m",
        "tests.waiting_service_fixture",
        str(root),
        card,
        stage,
    )
    assert wait_for(lambda: (root / "box.sock").exists() or future.done())
    if future.done():
        future.result()
    return future


def stop(root, service):
    marker = root / "stop"
    marker.touch()
    assert service.result(timeout=8) == "Waiting service exited."
    marker.unlink()
    assert not (root / "box.sock").exists()


def test_runtime_restores_cards_before_engine_connection_report(tmp_path, monkeypatch):
    from osiris.platform import FakeIdentity, RealFileSystem

    from tests.fake_notices import SilentNotices
    from tests.gtk.test_socket_transport import pump_until
    from tests.waiting_service_fixture import WaitingEngine
    from thoth.bootstrap import runtime as assembly
    from thoth.bootstrap.connection import Connected, EngineConnection
    from thoth.bootstrap.not_connected import NotConnected

    monkeypatch.setattr(EngineConnection, "run", EngineConnection.run_once)
    monkeypatch.setattr(assembly, "RECONNECT_SECONDS", 0)
    monkeypatch.setattr(assembly, "agent_environment", lambda _: {})
    home = tmp_path / "home"
    home.mkdir()
    (tmp_path / "pending").touch()
    engine = WaitingEngine(tmp_path, "form", False)

    def events(on_ready):
        on_ready()
        return iter(())

    engine.events = events
    runtime = assembly.build_runtime(
        RealFileSystem(),
        FakeIdentity(home=home),
        SilentNotices(),
        connect=lambda: Connected(engine, NotConnected().accounts, 1),
        recover=True,
    )
    cards_at_connect = []
    runtime.client.engine.subscribe(
        lambda state: (
            cards_at_connect.append(
                runtime.client.conversation("ses_prior").turns[-1].form
            )
            if state.connected
            else None
        )
    )
    with ThreadPoolExecutor(max_workers=1) as worker:
        connected = worker.submit(runtime.client.engine.start)
        assert pump_until(connected.done)
        connected.result()
    assert pump_until(lambda: bool(cards_at_connect))
    assert cards_at_connect == [engine.card]


def test_failed_approval_still_waiting_reopens_without_engine_reconnection(tmp_path):
    runner = SubprocessRunner(sink=lambda _: None)
    path = tmp_path / "box.sock"
    reports = []
    rpc = RpcClient(path, lambda method, data: reports.append((method, data)))
    (tmp_path / "fail-reply").touch()
    with ThreadPoolExecutor(max_workers=1) as worker:
        service = start(worker, runner, tmp_path, "approval", "raise")
        try:
            assert wait_for(lambda: (tmp_path / "raised").exists())
            rpc.start()
            rpc.call("screen.show", arguments("ses_prior", True))
            assert wait_for(lambda: any(method == "Snapshot" for method, _ in reports))
            answer = arguments("ses_prior", "request", Answer.ONCE, "")
            rpc.call("cards.answer_approval", answer)
            assert wait_for(
                lambda: any(
                    method == "Changed"
                    and data["change"]["event"]["type"] == "approval"
                    for method, data in reports
                )
            )
            assert (tmp_path / "pending").exists()
            assert not (tmp_path / "answered").exists()
            rpc.call("cards.answer_approval", answer)
            assert wait_for(lambda: (tmp_path / "answered").exists())
        finally:
            rpc.close()
            stop(tmp_path, service)

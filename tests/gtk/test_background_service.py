import sys
import time
from concurrent.futures import ThreadPoolExecutor

from osiris.platform import SubprocessRunner

from thoth.way_in.rpc_client import RpcClient
from thoth.way_in.wire_value import arguments, decode_value


def wait_for(check, timeout=6):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.01)
    return False


def test_headless_service_restores_history_answers_and_restarts_on_upgrade(tmp_path):
    runner = SubprocessRunner(sink=lambda _line: None)
    path = tmp_path / "box.sock"
    reports = []
    rpc = RpcClient(path, lambda method, params: reports.append((method, params)))
    with ThreadPoolExecutor(max_workers=1) as worker:
        service = worker.submit(
            runner.capture, sys.executable, "-m", "tests.service_fixture", str(tmp_path)
        )
        try:
            assert wait_for(lambda: path.exists() or service.done())
            if service.done():
                service.result()
            rpc.start()
            assert wait_for(
                lambda: decode_value(rpc.call("engine.state", arguments())).connected
            )
            restored = decode_value(
                rpc.call("history.conversation", arguments("ses_prior"))
            )
            assert restored.turns[0].answer == "Earlier answer"
            rpc.call("conversation.ask", arguments(None, None, "hello", (), "request"))
            assert wait_for(
                lambda: any(
                    method == "Changed"
                    and params["snapshot"]["turns"][-1]["state"] == "done"
                    for method, params in reports
                )
            )
            assert any(
                method == "Changed"
                and params["snapshot"]["turns"][-1]["answer"]
                == "The fake Engine answered."
                for method, params in reports
            )
        finally:
            rpc.close()
            (tmp_path / "upgrade").write_text("new")
        assert wait_for(service.done, 8)
        assert service.result() == "Headless service exited without importing GTK."
        assert not path.exists()


def test_service_restarts_on_an_owned_stale_socket(tmp_path) -> None:
    import socket

    path = tmp_path / "box.sock"
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as old:
        old.bind(str(path))
    runner = SubprocessRunner(sink=lambda _line: None)
    rpc = RpcClient(path, lambda *_: None)
    with ThreadPoolExecutor(max_workers=1) as worker:
        service = worker.submit(
            runner.capture, sys.executable, "-m", "tests.service_fixture", str(tmp_path)
        )

        def connected():
            if service.done():
                service.result()
            try:
                rpc.start()
                return True
            except OSError:
                return False

        try:
            assert wait_for(connected)
            assert wait_for(
                lambda: decode_value(rpc.call("engine.state", arguments())).connected
            )
            restored = decode_value(
                rpc.call("history.conversation", arguments("ses_prior"))
            )
            assert restored.turns[0].question == "Earlier question"
        finally:
            rpc.close()
            (tmp_path / "upgrade").write_text("new")
        assert wait_for(service.done, 8)
        assert service.result() == "Headless service exited without importing GTK."
        assert not path.exists()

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

import json
import os
import signal
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest
from osiris.platform import SubprocessRunner

from tests.gtk.test_background_service import wait_for
from tests.gtk.test_terminal_end_to_end import command, read
from tests.gtk.test_unattended_cards import start, stop


@pytest.mark.parametrize("mode", ["close", "kill"])
def test_terminal_continues_the_service_conversation_after_the_real_window_leaves(
    tmp_path, mode
):
    root = tmp_path / "r" / "osiris" / "harness"
    credential = root / "home" / ".local/state/opencode/service.json"
    credential.parent.mkdir(parents=True)
    credential.write_text(
        json.dumps(
            {"url": "http://localhost:1", "password": "synthetic-test-only", "pid": 1}
        )
    )
    runner = SubprocessRunner(sink=lambda _: None)
    path = root / "remote.sock"
    with ThreadPoolExecutor(max_workers=2) as worker:
        service = start(worker, runner, root, "form", "raise")
        screen = None
        try:
            assert wait_for(lambda: (root / "raised").exists())
            screen = worker.submit(
                runner.run,
                "dbus-run-session",
                "--",
                sys.executable,
                "-m",
                "tests.screen_survival_fixture",
                str(root),
                mode,
                check=False,
                quiet=True,
            )
            assert wait_for(
                lambda: (root / "screen-ready").exists() or screen.done(), 10
            )
            assert (root / "screen-ready").exists()
            screen_pid = int((root / "screen.pid").read_text())
            assert (root / "credential-reader").exists()
            assert int((root / "credential-reader").read_text()) != screen_pid
            if mode == "kill":
                assert not screen.done()
                os.kill(screen_pid, signal.SIGKILL)
                assert wait_for(screen.done)
                assert not screen.result().ok
            else:
                assert (root / "screen-closed").exists() and not screen.done()
            assert read(runner, path, "ses_prior")["turns"][-1]["cards"]["form"]
            assert_headless_terminal(runner, path)
            runner.capture(
                *command(path, "form", "ses_prior", "request", '{"name":"Timer"}')
            )
            assert wait_for(lambda: (root / "answered").exists())
            assert wait_for(
                lambda: read(runner, path, "ses_prior")["turns"][-1]["state"] == "done"
            )
            assert (
                "Continued after the card."
                in read(runner, path, "ses_prior")["turns"][-1]["answer"]
            )
        finally:
            (root / "screen-stop").touch()
            if screen is not None:
                assert wait_for(screen.done, 8)
            stop(root, service)
        if mode == "close":
            assert screen.result().ok


def assert_headless_terminal(runner, path):
    output = runner.capture(
        "env",
        f"HOME={path.parent / 'home'}",
        sys.executable,
        "-m",
        "tests.terminal_import_fixture",
        "--socket",
        str(path),
        "read",
        "ses_prior",
    )
    assert "synthetic-test-only" not in output
    assert json.loads(output)["session"] == "ses_prior"

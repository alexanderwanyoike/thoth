import json
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest
from osiris.platform import CommandError, SubprocessRunner

from tests.gtk.test_background_service import wait_for
from tests.gtk.test_unattended_cards import start, stop


def command(path, *args):
    return (
        "env",
        f"HOME={path.parent / 'home'}",
        sys.executable,
        "-m",
        "thoth.bootstrap.terminal",
        "--socket",
        str(path),
        *args,
    )


def read(runner, path, session):
    return json.loads(runner.capture(*command(path, "read", session)))


def watch(runner, worker, path, reports):
    return worker.submit(
        runner.stream,
        *command(path, "watch", "ses_prior"),
        check=False,
        on_line=lambda line: (
            reports.append(json.loads(line)) if line.startswith("{") else None
        ),
    )


@pytest.mark.parametrize("card", ["approval", "form"])
def test_terminal_screens_read_and_watch_an_unattended_card_on_both_sockets(
    tmp_path, card
):
    runner = SubprocessRunner(sink=lambda _: None)
    sockets = [tmp_path / name for name in ("box.sock", "remote.sock")]
    reports = [[], []]
    with ThreadPoolExecutor(max_workers=3) as worker:
        service = start(worker, runner, tmp_path, card, "raise")
        watchers = []
        try:
            assert wait_for(lambda: (tmp_path / "raised").exists())
            for path in sockets:
                listed = json.loads(runner.capture(*command(path, "list")))
                assert listed["items"][0]["session"] == "ses_prior"
                assert read(runner, path, "ses_prior")["turns"][-1]["cards"][card]
            watchers = [
                watch(runner, worker, path, inbox)
                for path, inbox in zip(sockets, reports, strict=True)
            ]
            assert wait_for(
                lambda: all(
                    inbox and inbox[0]["method"] == "Snapshot" for inbox in reports
                )
            )
            answer = (
                command(sockets[0], "approve", "ses_prior", "request", "once")
                if card == "approval"
                else command(
                    sockets[1], "form", "ses_prior", "request", '{"name":"Timer"}'
                )
            )
            runner.capture(*answer)
            assert wait_for(lambda: all(ended(inbox) for inbox in reports))
            assert changes(reports[0]) == changes(reports[1])
            assert all(
                not read(runner, path, "ses_prior")["turns"][-1]["cards"][card]
                for path in sockets
            )
            with pytest.raises(CommandError, match="answered on another screen"):
                runner.capture(*answer)
        finally:
            stop(tmp_path, service)
        for watcher in watchers:
            result = watcher.result(timeout=5)
            assert result.returncode == 1
            assert "Thoth is not reachable" in result.stdout


def changes(inbox):
    found = []
    for report in inbox:
        if report["method"] == "Changed":
            change = report["params"]["change"]
            found.append(change)
            if change["event"]["type"] == "finished":
                break
    return found


def ended(inbox):
    return any(
        report["method"] == "Changed"
        and report["params"]["snapshot"] is not None
        and report["params"]["snapshot"]["turns"][-1]["state"] == "done"
        and "Continued after the card."
        in report["params"]["snapshot"]["turns"][-1]["answer"]
        for report in inbox
    )


def test_terminal_reads_the_remote_admin_card_without_password_fields(tmp_path):
    runner = SubprocessRunner(sink=lambda _: None)
    path = tmp_path / "remote.sock"
    with ThreadPoolExecutor(max_workers=1) as worker:
        service = worker.submit(
            runner.capture,
            sys.executable,
            "-m",
            "tests.screen_socket_fixture",
            str(tmp_path),
        )
        try:
            assert wait_for(path.exists)
            card = read(runner, path, "ses_1")["turns"][-1]["cards"]["admin"]
            assert card == {
                "type": "approve_on_box",
                "message": "Approve on the box",
                "minutes_left": 5,
            }
        finally:
            (tmp_path / "stop").touch()
        assert service.result(timeout=8) == "The fake service exited."


def test_terminal_asks_and_stops_an_active_conversation(tmp_path):
    runner = SubprocessRunner(sink=lambda _: None)
    path = tmp_path / "remote.sock"
    with ThreadPoolExecutor(max_workers=1) as worker:
        service = worker.submit(
            runner.capture, sys.executable, "-m", "tests.service_fixture", str(tmp_path)
        )
        try:
            assert wait_for(path.exists)
            assert wait_for(lambda: read(runner, path, "ses_prior") is not None)
            runner.capture(*command(path, "stop", "ses_prior"))
            assert wait_for(
                lambda: (
                    read(runner, path, "ses_prior")["turns"][-1]["state"] == "stopped"
                )
            )
            asked = [
                json.loads(line)
                for line in runner.capture(*command(path, "ask", "hello")).splitlines()
            ]
            opened = next(
                report["params"]["session"]
                for report in asked
                if isinstance(report, dict)
                and report.get("method") == "Asking"
                and report["params"].get("event") == "opened"
            )
            assert wait_for(
                lambda: read(runner, path, opened)["turns"][-1]["state"] == "done"
            )
            assert (
                read(runner, path, opened)["turns"][-1]["answer"]
                == "The fake Engine answered."
            )
        finally:
            (tmp_path / "upgrade").write_text("new")
        assert wait_for(service.done, 8)
        assert service.result() == "Headless service exited without importing GTK."

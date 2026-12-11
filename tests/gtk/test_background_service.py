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
            assert restored.busy
            rpc.call("screen.show", arguments("ses_prior", True))
            rpc.call("conversation.stop", arguments("ses_prior"))
            assert wait_for(
                lambda: (
                    not decode_value(
                        rpc.call("history.conversation", arguments("ses_prior"))
                    ).busy
                )
            )
            rpc.call(
                "conversation.ask",
                arguments("ses_prior", None, None, "hello", (), "request"),
            )
            assert wait_for(
                lambda: any(
                    method == "Changed"
                    and params["snapshot"] is not None
                    and params["snapshot"]["turns"][-1]["state"] == "done"
                    for method, params in reports
                )
            )
            assert any(
                method == "Changed"
                and params["snapshot"] is not None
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
            assert restored.busy
            rpc.call("conversation.stop", arguments("ses_prior"))
        finally:
            rpc.close()
            (tmp_path / "upgrade").write_text("new")
        assert wait_for(service.done, 8)
        assert service.result() == "Headless service exited without importing GTK."
        assert not path.exists()


def test_service_quits_the_glib_loop_to_restart_when_the_marker_changes(tmp_path):
    import os
    from threading import Event
    from types import SimpleNamespace

    from tests.gtk.test_socket_areas import fake_service
    from thoth.bootstrap.service import ServiceOptions, run_service

    started = Event()
    client, _calls = fake_service()
    client.engine.start = started.set
    client.screen.live = dict
    client.programs.any_busy = lambda: False
    path = tmp_path / "box.sock"
    upgrades = [SimpleNamespace(restart_due=lambda *, in_use: not in_use)]
    assert (
        run_service(
            client,
            path,
            os.getuid(),
            upgrades,
            options=ServiceOptions(presence=lambda *_: False, poll=1),
        )
        == os.EX_TEMPFAIL
    )
    assert started.is_set()
    assert not path.exists()


def test_service_watches_busy_conversations_and_programs() -> None:
    from types import SimpleNamespace

    from thoth.bootstrap.service import service_in_use
    from thoth.conversations import Conversation

    talk = Conversation()
    client = SimpleNamespace(
        screen=SimpleNamespace(live=lambda: {"ses_1": talk}),
        programs=SimpleNamespace(any_busy=lambda: False),
    )
    assert not service_in_use(client)
    talk.asked("hello")
    assert service_in_use(client)
    client.screen.live = dict
    client.programs.any_busy = lambda: True
    assert service_in_use(client)


def test_a_newer_screen_lets_a_card_stop_holding_the_service() -> None:
    """The newer Screen cannot answer the old service's card, and the card
    comes back from the Engine after the restart."""
    from types import SimpleNamespace

    from thoth.bootstrap.service import service_in_use
    from thoth.conversations import Conversation
    from thoth.engine import FormAsked

    talk = Conversation()
    talk.asked("hello")
    talk.apply(FormAsked("ses_1", "que_1", ()))
    client = SimpleNamespace(
        screen=SimpleNamespace(live=lambda: {"ses_1": talk}),
        programs=SimpleNamespace(any_busy=lambda: False),
    )
    assert talk.waits_for_person
    assert service_in_use(client)
    assert not service_in_use(client, newer_screen=True)


def test_the_service_entrypoint_uses_the_named_runtime_socket(tmp_path, monkeypatch):
    from thoth.bootstrap import service
    from thoth.conversations.adapters.desktop_notices import DesktopNotices

    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    calls = []
    desktops = []
    sinks = []
    build = service.build_runtime

    def wired(files, identity, notices, **kwargs):
        sinks.append(notices)
        return build(files, identity, notices, **kwargs)

    monkeypatch.setattr(service, "build_runtime", wired)
    from types import SimpleNamespace

    monkeypatch.setattr(
        service,
        "DesktopBus",
        lambda app, admin: (
            desktops.append((app.get_application_id(), admin))
            or SimpleNamespace(open=lambda _: None, close=lambda: None)
        ),
    )
    monkeypatch.setattr(
        service, "run_service", lambda *args, **_kwargs: calls.append(args) or 0
    )
    assert service.main() == 0
    assert calls[0][1] == tmp_path / "osiris" / "harness" / "box.sock"
    assert desktops[0][0] == "dev.osiris.Harness.Service"
    assert isinstance(sinks[0], DesktopNotices)


def test_upgrade_waits_for_answer_finalization(tmp_path):
    import os
    from threading import Event, Timer
    from types import SimpleNamespace

    from tests.gtk.test_socket_areas import fake_service
    from thoth.bootstrap.service import ServiceOptions, run_service
    from thoth.loop_work import LoopWork

    client, _ = fake_service()
    client.engine.start = lambda: None
    client.screen.live = dict
    client.programs.any_busy = lambda: False
    work = LoopWork(lambda _: None)
    release = Event()
    ended = []
    busy_checks = []
    work.run(release.wait, ended.append)

    def due(*, in_use):
        busy_checks.append(in_use)
        if in_use:
            release.set()
        return not in_use

    fallback = Timer(5, release.set)
    fallback.daemon = True
    fallback.start()
    try:
        result = run_service(
            client,
            tmp_path / "box.sock",
            os.getuid(),
            [SimpleNamespace(restart_due=due)],
            options=ServiceOptions(
                presence=lambda *_: False, poll=1, background_busy=work.busy
            ),
        )
    finally:
        fallback.cancel()
    assert result == os.EX_TEMPFAIL
    assert busy_checks[0]
    assert ended == [True]


def test_a_newer_screen_does_not_end_a_waiting_sudo() -> None:
    """The askpass helper waits on the service itself, so a restart kills the
    sudo; the admin card does not come back from the Engine, and it lapses
    within minutes anyway."""
    from types import SimpleNamespace

    from thoth.bootstrap.service import service_in_use
    from thoth.conversations import Conversation
    from thoth.permissions import AdminRequest

    talk = Conversation()
    talk.asked("install cowsay")
    talk.needs_password(AdminRequest(("pacman", "-S", "cowsay"), "root", False))
    client = SimpleNamespace(
        screen=SimpleNamespace(live=lambda: {"ses_1": talk}),
        programs=SimpleNamespace(any_busy=lambda: False),
    )
    assert service_in_use(client, newer_screen=True)

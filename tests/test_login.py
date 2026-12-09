from osiris.platform import FakeRunner

from thoth.bootstrap.login import login_arguments


def test_login_starts_the_user_service_then_passes_window_arguments():
    runner = FakeRunner()
    arguments = login_arguments(
        ["/usr/bin/osiris-harness", "--login", "--gapplication-service"], runner
    )
    assert runner.commands == ["systemctl --user start thoth.service"]
    assert arguments == ["/usr/bin/osiris-harness", "--gapplication-service"]


def test_dbus_window_activation_does_not_start_systemd_again():
    runner = FakeRunner()
    arguments = ["/usr/bin/osiris-harness", "--gapplication-service"]
    assert login_arguments(arguments, runner) == arguments
    assert runner.commands == []


def test_a_login_start_failure_still_allows_the_window_to_start():
    runner = FakeRunner(results={"systemctl": OSError("missing manager")})
    assert login_arguments(["screen", "--login", "--gapplication-service"], runner) == [
        "screen",
        "--gapplication-service",
    ]


def test_screen_restart_replaces_the_interpreter_with_the_entrypoint(monkeypatch):
    import sys

    from thoth.bootstrap import login

    calls = []
    monkeypatch.setattr(
        login.os, "execv", lambda program, arguments: calls.append((program, arguments))
    )
    login.restart_screen("/usr/share/osiris/harness/main.py")
    assert calls == [
        (
            sys.executable,
            [
                sys.executable,
                "/usr/share/osiris/harness/main.py",
                "--gapplication-service",
            ],
        )
    ]

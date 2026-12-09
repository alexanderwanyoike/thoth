import sys

from osiris.platform import SubprocessRunner


def test_the_gio_notice_adapter_sends_and_clicks_through_the_notification_bus():
    runner = SubprocessRunner(sink=lambda _: None)
    assert (
        runner.capture(
            "dbus-run-session",
            "--",
            sys.executable,
            "-m",
            "tests.service_notice_fixture",
        )
        == "Notification, click and withdrawal crossed the session bus."
    )

import os
import sys

from osiris.platform import SubprocessRunner

from tests.scripts import ROOT
from tests.test_setup_install import harness_setup


def test_public_action_starts_an_absent_gtk_screen(tmp_path):
    setup = harness_setup()
    data = tmp_path / "data"
    services = data / "dbus-1" / "services"
    services.mkdir(parents=True)
    path = services / "dev.osiris.Harness.Screen.service"
    activation = setup.SCREEN_SERVICE.replace(
        "Exec=/usr/bin/osiris-harness --gapplication-service",
        f"Exec={sys.executable} -m tests.activated_screen_fixture {tmp_path}",
    )
    path.write_text(activation)
    runner = SubprocessRunner(sink=lambda _: None)
    assert (
        runner.capture(
            "env",
            f"XDG_DATA_HOME={data}",
            f"XDG_RUNTIME_DIR={tmp_path}",
            f"PYTHONPATH={ROOT}:{os.environ.get('PYTHONPATH', '')}",
            "dbus-run-session",
            "--",
            sys.executable,
            "-m",
            "tests.cold_activation_fixture",
            str(tmp_path),
        )
        == "The cold D-Bus action opened the GTK Screen on ses_1."
    )

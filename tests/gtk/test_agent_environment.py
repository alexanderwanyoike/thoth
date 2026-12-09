"""The service sets the agent's environment before any thread runs."""

import os

from osiris.platform import FakeIdentity, RealFileSystem

from tests.fake_notices import SilentNotices
from thoth.bootstrap.runtime import build_runtime
from thoth.permissions import HELPER


def test_the_agents_environment_is_set_before_the_engine_thread_starts(
    tmp_path, monkeypatch
) -> None:
    """Set on the Engine's thread, it changed the environment while the main
    loop could read it, which GLib documents as unsafe."""
    monkeypatch.delenv("SUDO_ASKPASS", raising=False)
    monkeypatch.setenv("PATH", os.environ["PATH"])
    home = tmp_path / "home"
    home.mkdir()

    def connect():
        raise AssertionError("no Engine is started in this test")

    build_runtime(
        RealFileSystem(), FakeIdentity(home=home), SilentNotices(), connect=connect
    )
    assert os.environ["SUDO_ASKPASS"] == HELPER

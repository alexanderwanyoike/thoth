"""What thoth-setup leaves for a running Thoth, which restarts on it."""

from __future__ import annotations

from osiris.platform import FakeFileSystem
from osiris.provision.upgrade import Upgrade

from thoth.upgrade import MARKER, mark_setup


def test_every_setup_is_seen_by_a_running_thoth() -> None:
    """Also one of the same version, such as a package built again."""
    files = FakeFileSystem()
    mark_setup(files, now=1)
    running = Upgrade(files, MARKER)
    assert not running.happened()

    mark_setup(files, now=2)

    assert running.happened()

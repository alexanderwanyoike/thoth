"""The service forgets attached files that were never sent when it starts."""

import os
import time

from osiris.platform import FakeIdentity, RealFileSystem

from tests.fake_notices import SilentNotices
from thoth.bootstrap.runtime import build_runtime
from thoth.conversations.adapters.attachment_files import ATTACHMENTS


def test_the_service_forgets_old_unsent_files_when_it_starts(tmp_path) -> None:
    home = tmp_path / "home"
    unsent = home / ATTACHMENTS / "unsent"
    unsent.mkdir(parents=True)
    (old := unsent / "old").write_bytes(b"png")
    (recent := unsent / "recent").write_bytes(b"png")
    two_days_ago = time.time() - 2 * 24 * 60 * 60
    os.utime(old, (two_days_ago, two_days_ago))

    def connect():
        raise AssertionError("no Engine is started in this test")

    build_runtime(
        RealFileSystem(),
        FakeIdentity(home=home),
        SilentNotices(),
        connect=connect,
        recover=True,
    )

    assert not old.exists()
    assert recent.exists()

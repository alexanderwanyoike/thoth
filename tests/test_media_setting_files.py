"""The media settings on disk, where Osiris kept them before."""

from pathlib import Path

from osiris.platform import FakeFileSystem

from thoth.media.adapters.fal_key_file import FileFalKey
from thoth.media.adapters.key import KEY_FILE
from thoth.media.adapters.limit_setting import LIMIT_FILE
from thoth.media.adapters.limit_setting_file import FileLimitSetting

HOME = Path("/home/tester")


def test_the_fal_key_is_kept_in_its_file_and_removed() -> None:
    files = FakeFileSystem()
    key = FileFalKey(files, HOME)

    key.save("a-key")
    assert key.read() == "a-key"
    assert files.exists(HOME / KEY_FILE)

    key.remove()
    assert key.read() is None


def test_the_daily_limit_is_kept_in_its_file_and_turned_off() -> None:
    files = FakeFileSystem()
    limit = FileLimitSetting(files, HOME)

    limit.set(20)
    assert limit.read() == 20
    assert files.read(HOME / LIMIT_FILE) == "20\n"

    limit.set(None)
    assert limit.read() is None

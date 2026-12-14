import threading
import time
from pathlib import Path

from osiris.platform import RealFileSystem

from thoth.conversations.adapters.picture_sites_file import PictureSitesFile


def test_no_site_is_allowed_at_first(tmp_path: Path) -> None:
    assert PictureSitesFile(RealFileSystem(), tmp_path).allowed() == frozenset()


def test_an_allowed_site_is_kept_in_the_persons_config(tmp_path: Path) -> None:
    PictureSitesFile(RealFileSystem(), tmp_path).allow("example.test")
    PictureSitesFile(RealFileSystem(), tmp_path).allow("python.org")

    sites = PictureSitesFile(RealFileSystem(), tmp_path)
    assert sites.allowed() == {"example.test", "python.org"}
    assert (tmp_path / ".config/osiris/harness/picture-sites").read_text() == (
        "example.test\npython.org\n"
    )


def test_a_site_allowed_twice_is_kept_once(tmp_path: Path) -> None:
    sites = PictureSitesFile(RealFileSystem(), tmp_path)
    sites.allow("example.test")
    sites.allow("example.test")
    assert (tmp_path / ".config/osiris/harness/picture-sites").read_text() == (
        "example.test\n"
    )


class SlowReads(RealFileSystem):
    """Reads slowly, so two allows read the same list before either writes."""

    def read(self, path: Path) -> str:
        text = super().read(path)
        time.sleep(0.05)
        return text


def test_two_sites_allowed_at_once_are_both_kept(tmp_path: Path) -> None:
    """Each Way in call runs on its own thread; a Show on two cards close
    together lost one site."""
    sites = PictureSitesFile(SlowReads(), tmp_path)
    sites.allow("first.test")
    allows = [
        threading.Thread(target=sites.allow, args=(site,))
        for site in ("one.test", "two.test")
    ]
    for each in allows:
        each.start()
    for each in allows:
        each.join(5)

    assert sites.allowed() == {"first.test", "one.test", "two.test"}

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

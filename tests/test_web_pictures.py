from pathlib import Path

import pytest

from thoth.conversations.application import WebPictures

SHOT = "https://example.test/shot.png"
KEPT = Path("/home/tester/.cache/osiris/harness/embeds/1")


class Downloads:
    def __init__(self) -> None:
        self.asked: list[str] = []

    def fetched(self, address: str) -> Path:
        self.asked.append(address)
        return KEPT


class Sites:
    def __init__(self, *allowed: str) -> None:
        self.sites = set(allowed)

    def allowed(self) -> frozenset[str]:
        return frozenset(self.sites)

    def allow(self, site: str) -> None:
        self.sites.add(site)


def test_a_picture_from_a_site_not_allowed_is_not_downloaded() -> None:
    """An answer the model was tricked into writing could carry a secret in
    the address, and fetching it would send the secret to that site."""
    downloads = Downloads()
    with pytest.raises(
        ValueError, match=r"^Pictures from example\.test are not shown yet$"
    ):
        WebPictures(downloads, Sites()).fetched(SHOT)
    assert downloads.asked == []


def test_a_picture_from_an_allowed_site_is_downloaded() -> None:
    downloads = Downloads()
    assert WebPictures(downloads, Sites("example.test")).fetched(SHOT) == KEPT
    assert downloads.asked == [SHOT]


def test_a_site_allowed_once_shows_its_pictures_from_then_on() -> None:
    sites = Sites()
    pictures = WebPictures(Downloads(), sites)
    assert not pictures.allowed("example.test")

    pictures.allow("Example.TEST")

    assert pictures.allowed("example.test")
    assert pictures.fetched(SHOT) == KEPT

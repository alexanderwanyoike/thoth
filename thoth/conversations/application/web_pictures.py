from pathlib import Path
from urllib.parse import urlsplit

from thoth.conversations.ports import Downloads, PictureSites


class WebPictures:
    """Answers show a picture from the web only from a site the person
    allowed: an answer the model was tricked into writing could carry a
    secret in the address, and loading it would send the secret there."""

    def __init__(self, downloads: Downloads, sites: PictureSites) -> None:
        self._downloads = downloads
        self._sites = sites

    def allowed(self, site: str) -> bool:
        return site.lower() in self._sites.allowed()

    def allow(self, site: str) -> None:
        self._sites.allow(site.lower())

    def fetched(self, address: str) -> Path:
        site = urlsplit(address).hostname or ""
        if not self.allowed(site):
            raise ValueError(f"Pictures from {site} are not shown yet")
        return self._downloads.fetched(address)

import hashlib
from pathlib import Path
from urllib.parse import urlsplit

from osiris.platform import FileSystem, HttpClient, HttpError

#: Relative to the home: copies that can be fetched again, not the person's data.
EMBEDS = ".cache/osiris/harness/embeds"
#: The largest picture or video an answer shows from the web; the download is
#: held in memory before it is kept.
_LARGEST = 64 * 1024 * 1024


class WebEmbeds:
    """The pictures and videos answers show from the web, each fetched once."""

    def __init__(self, http: HttpClient, files: FileSystem, home: Path) -> None:
        self._http = http
        self._files = files
        self._folder = home / EMBEDS

    def fetched(self, address: str) -> Path:
        if urlsplit(address).scheme != "https":
            raise ValueError(f"Only https addresses are shown: {address}")
        kept = self._folder / hashlib.sha256(address.encode()).hexdigest()
        if not self._files.exists(kept):
            try:
                body = self._http.download(address, limit=_LARGEST)
            except HttpError as error:
                raise ValueError(_reason(error)) from error
            self._files.write_bytes(kept, body)
        return kept


def _reason(error: HttpError) -> str:
    """A site's error page is no reason to show; status 0 is no status, and
    the client's text then says what went wrong."""
    return f"HTTP {error.status}" if error.status else error.body

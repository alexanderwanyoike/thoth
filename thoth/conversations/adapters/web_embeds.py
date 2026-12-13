import hashlib
import threading
from pathlib import Path
from urllib.parse import urlsplit

from osiris.platform import FileSystem, HttpClient, HttpError

#: Relative to the home: copies that can be fetched again, not the person's data.
EMBEDS = ".cache/osiris/harness/embeds"
#: The largest picture or video an answer shows from the web; the download is
#: held in memory before it is kept.
_LARGEST = 64 * 1024 * 1024


#: How each kind an answer shows begins: (offset, bytes).
_SIGNATURES = (
    (0, b"\x89PNG\r\n\x1a\n"),
    (0, b"\xff\xd8\xff"),
    (0, b"GIF8"),
    (8, b"WEBP"),
    (0, b"BM"),
    (4, b"ftyp"),
    (0, b"\x1a\x45\xdf\xa3"),
    (0, b"OggS"),
)


def _picture_or_video(body: bytes) -> bool:
    if any(body.startswith(start, at) for at, start in _SIGNATURES):
        return True
    head = body[:1024].lstrip().lower()
    return b"<svg" in head and not head.startswith((b"<!doctype html", b"<html"))


class WebEmbeds:
    """The pictures and videos answers show from the web, each fetched once."""

    def __init__(self, http: HttpClient, files: FileSystem, home: Path) -> None:
        self._http = http
        self._files = files
        self._folder = home / EMBEDS
        self._guard = threading.Lock()
        #: One lock for each address, so two turns asking at once download once.
        self._fetching: dict[str, threading.Lock] = {}

    def fetched(self, address: str) -> Path:
        if urlsplit(address).scheme != "https":
            raise ValueError(f"Only https addresses are shown: {address}")
        kept = self._folder / hashlib.sha256(address.encode()).hexdigest()
        with self._guard:
            fetching = self._fetching.setdefault(kept.name, threading.Lock())
        with fetching:
            if not self._files.exists(kept):
                self._keep(address, kept)
        return kept

    def _keep(self, address: str, kept: Path) -> None:
        try:
            body = self._http.download(address, limit=_LARGEST)
        except HttpError as error:
            raise ValueError(_reason(error)) from error
        if not _picture_or_video(body):
            raise ValueError("This is not a picture or a video")
        # Written beside its place and moved in, so a cut-off write is never
        # taken for the picture.
        part = kept.with_suffix(".part")
        self._files.write_bytes(part, body)
        part.replace(kept)


def _reason(error: HttpError) -> str:
    """A site's error page is no reason to show; status 0 is no status, and
    the client's text then says what went wrong."""
    return f"HTTP {error.status}" if error.status else error.body

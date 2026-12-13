import threading
from pathlib import Path

from osiris.platform import FileSystem

#: Relative to the home: the person's choices, one site a line.
PICTURE_SITES = ".config/osiris/harness/picture-sites"


class PictureSitesFile:
    """The sites the person allowed answers to show pictures from."""

    def __init__(self, files: FileSystem, home: Path) -> None:
        self._files = files
        self._path = home / PICTURE_SITES
        self._writing = threading.Lock()

    def allowed(self) -> frozenset[str]:
        if not self._files.exists(self._path):
            return frozenset()
        return frozenset(
            line.strip()
            for line in self._files.read(self._path).splitlines()
            if line.strip()
        )

    def allow(self, site: str) -> None:
        with self._writing:
            sites = sorted(self.allowed() | {site})
            self._files.write(self._path, "".join(f"{each}\n" for each in sites))

from pathlib import Path
from typing import Protocol


class EmbedsClient(Protocol):
    def fetched(self, address: str) -> Path:
        """The file on the box that holds a picture or a video an answer
        shows from the web. A ValueError, or over the socket any failure,
        says why there is none."""
        ...

    def allowed(self, site: str) -> bool:
        """Whether the person allowed answers to show pictures from a site."""
        ...

    def allow(self, site: str) -> None: ...

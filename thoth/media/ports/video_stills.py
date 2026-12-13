from pathlib import Path
from typing import Protocol

from thoth.media.domain.still import Still


class VideoStills(Protocol):
    def stills(self, video: Path, into: Path) -> tuple[float, tuple[Still, ...]]:
        """The video's length in seconds, and stills spread over it, saved in
        ``into``; NoStills when there are none."""
        ...

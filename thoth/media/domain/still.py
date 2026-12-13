from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Still:
    """One frame of a video, saved as a picture, and when in the video it is."""

    path: Path
    #: Seconds from the start.
    at: float

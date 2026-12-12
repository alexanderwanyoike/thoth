from dataclasses import dataclass
from pathlib import Path
from typing import Literal


@dataclass(frozen=True)
class Attachment:
    """An image or a video the person attached, as Thoth keeps it."""

    id: str
    media_type: str
    #: The file's name when the person attached it, for the window to show.
    name: str
    #: Where Thoth keeps its copy.
    path: Path
    size: int

    @property
    def kind(self) -> Literal["image", "video"]:
        return "video" if self.media_type.startswith("video/") else "image"

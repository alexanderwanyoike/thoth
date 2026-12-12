from pathlib import Path
from typing import Protocol

from thoth.conversations import Attachment


class AttachmentsClient(Protocol):
    def keep(self, source: Path, name: str) -> Attachment:
        """Keep a copy of an image or a video the person attached. A
        ValueError says why another file is refused; in process, a file that
        cannot be read raises its OSError, which the socket also gives as a
        ValueError."""
        ...

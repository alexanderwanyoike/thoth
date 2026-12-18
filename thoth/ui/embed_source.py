from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from thoth.background import Background
from thoth.ui.answer_embed import Fetch, no_fetch
from thoth.ui.videos import Videos


def _no_folder() -> Path:
    """With no Conversation folder, only absolute paths find a file."""
    return Path("/")


@dataclass(frozen=True)
class EmbedSource:
    """Where an answer's pictures and videos come from: files from the
    Conversation's folder, and addresses on the web through the service."""

    folder: Callable[[], Path] = _no_folder
    fetch: Fetch = no_fetch
    videos: Videos = field(default_factory=Videos)
    background: Background | None = None

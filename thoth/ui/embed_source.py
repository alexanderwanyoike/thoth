from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from thoth.ui.answer_embed import Fetch, no_fetch


def _no_folder() -> Path:
    """With no Conversation folder, only absolute paths find a file."""
    return Path("/")


@dataclass(frozen=True)
class EmbedSource:
    """Where an answer's pictures and videos come from: files from the
    Conversation's folder, and addresses on the web through the service."""

    folder: Callable[[], Path] = _no_folder
    fetch: Fetch = no_fetch

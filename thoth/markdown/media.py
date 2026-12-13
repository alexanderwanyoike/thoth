"""The pictures and videos a paragraph shows, from its inline tokens."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Literal
from urllib.parse import unquote, urlsplit

from markdown_it.token import Token

from thoth.markdown.blocks import Media

_IMAGES = frozenset((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"))
_VIDEOS = frozenset((".mp4", ".m4v", ".webm", ".mov", ".mkv", ".ogv"))


def _kind(source: str) -> Literal["image", "video"] | None:
    suffix = PurePosixPath(urlsplit(source).path).suffix.lower()
    if suffix in _VIDEOS:
        return "video"
    return "image" if suffix in _IMAGES else None


def media_of(tokens: Sequence[Token]) -> list[Media]:
    """An image is shown whatever its file; a link only when it names a
    picture or a video, so links to pages and files stay links."""
    found: list[Media] = []
    for at, token in enumerate(tokens):
        source = str(token.attrs.get("src") or token.attrs.get("href") or "")
        if not on_this_computer(source):
            continue
        if token.type == "image":
            found.append(Media(source, token.content, _kind(source) or "image"))
        elif token.type == "link_open":
            kind = _kind(source)
            if kind is not None:
                found.append(Media(source, _link_text(tokens[at + 1 :]), kind))
    return found


def _link_text(tokens: Sequence[Token]) -> str:
    text: list[str] = []
    for token in tokens:
        if token.type == "link_close":
            break
        text.append(token.content)
    return "".join(text)


def on_this_computer(source: str) -> bool:
    """A path or a file URI, as opposed to an address on another machine."""
    return urlsplit(source).scheme in ("", "file")


def media_file(source: str, folder: Path) -> Path | None:
    """The file a picture or a video names: a path, absolute or from the
    Conversation's folder, or a file URI; None for anything on another
    machine."""
    parts = urlsplit(source)
    if parts.scheme == "file":
        local = parts.netloc in ("", "localhost")
        return Path(unquote(parts.path)) if local else None
    if parts.scheme:
        return None
    return folder / unquote(parts.path)

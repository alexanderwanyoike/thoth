"""The pictures and videos a paragraph shows, from its inline tokens."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path, PurePosixPath
from typing import Literal
from urllib.parse import unquote, urlsplit

from markdown_it.token import Token

from thoth.markdown.blocks import Embed

_IMAGES = frozenset((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"))
_VIDEOS = frozenset((".mp4", ".m4v", ".webm", ".mov", ".mkv", ".ogv"))


def _kind(source: str) -> Literal["image", "video"] | None:
    suffix = PurePosixPath(urlsplit(source).path).suffix.lower()
    if suffix in _VIDEOS:
        return "video"
    return "image" if suffix in _IMAGES else None


def _found(tokens: Sequence[Token]) -> Iterator[tuple[int, Embed]]:
    """Each picture or video with its token's index. An image is shown
    whatever its file; a link only when it names a picture or a video, so
    links to pages and files stay links, and a picture inside such a link is
    the link's, not one of its own."""
    inside: list[bool] = []
    for at, token in enumerate(tokens):
        source = str(token.attrs.get("src") or token.attrs.get("href") or "")
        local = shown(source)
        if token.type == "link_open":
            kind = _kind(source) if local else None
            inside.append(kind is not None)
            if kind is not None:
                yield at, Embed(source, _link_text(tokens[at + 1 :]), kind)
        elif token.type == "link_close" and inside:
            inside.pop()
        elif token.type == "image" and local and not any(inside):
            yield at, Embed(source, token.content, _kind(source) or "image")


def embeds_of(tokens: Sequence[Token]) -> list[Embed]:
    return [embed for _, embed in _found(tokens)]


def pieces(tokens: Sequence[Token]) -> list[Sequence[Token] | Embed]:
    """A paragraph's runs of text with its pictures between them where they
    were written; what sits inside a link or emphasis comes after, their
    text staying in the run."""
    found = dict(_found(tokens))
    out: list[Sequence[Token] | Embed] = []
    run: list[Token] = []
    depth = 0
    for at, token in enumerate(tokens):
        # Any open tag, a link's or emphasis', holds the picture: splitting
        # there would cut the tag in two.
        depth += token.nesting
        if depth == 0 and token.type == "image" and at in found:
            out += [run, found.pop(at)]
            run = []
        else:
            run.append(token)
    return [*out, run, *found.values()]


def _link_text(tokens: Sequence[Token]) -> str:
    text: list[str] = []
    for token in tokens:
        if token.type == "link_close":
            break
        text.append(token.content)
    return "".join(text)


def shown(source: str) -> bool:
    """A path, a file URI or an https address: what an answer can show.
    Plain http is not, as what comes over it can be changed on the way."""
    return urlsplit(source).scheme in ("", "file", "https")


def on_the_web(source: str) -> bool:
    """Whether the service must fetch the picture or video first."""
    return urlsplit(source).scheme == "https"


def embed_file(source: str, folder: Path) -> Path | None:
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


def site_of(source: str) -> str:
    """The host an address on the web is on, as the person allows it."""
    return (urlsplit(source).hostname or "").lower()

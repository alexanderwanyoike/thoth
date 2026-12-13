"""The blocks an answer is parsed into, each drawn by its own widget."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Heading:
    level: int
    markup: str


@dataclass(frozen=True)
class Paragraph:
    markup: str


@dataclass(frozen=True)
class Code:
    language: str | None
    source: str


@dataclass(frozen=True)
class ListItem:
    depth: int
    marker: str
    markup: str


@dataclass(frozen=True)
class ListBlock:
    items: tuple[ListItem, ...]


@dataclass(frozen=True)
class Quote:
    markup: str


@dataclass(frozen=True)
class Table:
    header: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class Rule:
    pass


@dataclass(frozen=True)
class Embed:
    """A picture or a video the answer shows, by where the model said it is."""

    source: str
    alt: str
    kind: Literal["image", "video"]


Block = Heading | Paragraph | Code | ListBlock | Quote | Table | Rule | Embed

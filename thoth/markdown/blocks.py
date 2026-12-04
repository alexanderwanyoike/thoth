"""The blocks an answer is parsed into, each drawn by its own widget."""

from __future__ import annotations

from dataclasses import dataclass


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


Block = Heading | Paragraph | Code | ListBlock | Quote | Table | Rule

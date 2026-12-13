"""Answers parsed into blocks, each drawn by its own widget in the drawer,
with inline text as Pango markup."""

from __future__ import annotations

from collections.abc import Sequence

from thoth.markdown.answer_parser import AnswerParser
from thoth.markdown.blocks import (
    Block,
    Code,
    Embed,
    Heading,
    ListBlock,
    ListItem,
    Paragraph,
    Quote,
    Rule,
    Table,
)
from thoth.markdown.embeds import embed_file, on_the_web, site_of
from thoth.markdown.inline import PAD, InlineStyle
from thoth.markdown.reader import BlockReader

__all__ = [
    "PAD",
    "Block",
    "Code",
    "Embed",
    "Heading",
    "InlineStyle",
    "ListBlock",
    "ListItem",
    "Paragraph",
    "Quote",
    "Rule",
    "Table",
    "embed_file",
    "first_line",
    "next_step",
    "on_the_web",
    "parse",
    "site_of",
    "unchanged_prefix",
]

_PARSER = AnswerParser("commonmark", {"html": False}).enable("table")
_PARSER.enable("strikethrough")


def parse(text: str, style: InlineStyle) -> list[Block]:
    return BlockReader(_PARSER.parse(text), style).read()


def unchanged_prefix(before: Sequence[Block], after: Sequence[Block]) -> int:
    """How many leading blocks a redraw can keep as they are."""
    count = 0
    for old, new in zip(before, after, strict=False):
        if old != new:
            break
        count += 1
    return count


def first_line(text: str) -> str:
    """The first block of text in an answer, plain and on one line."""
    for token in _PARSER.parse(text):
        if token.type == "inline":
            return "".join(
                " " if child.type in ("softbreak", "hardbreak") else child.content
                for child in token.children or []
            ).strip()
    return ""


def next_step(answer: str) -> str:
    """An answer made ready for the text of its next step, which starts a
    paragraph of its own."""
    return answer.rstrip("\n") + "\n\n" if answer else ""

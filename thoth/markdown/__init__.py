"""Answers parsed into blocks, each drawn by its own widget in the drawer,
with inline text as Pango markup."""

from __future__ import annotations

from collections.abc import Sequence

from markdown_it import MarkdownIt

from thoth.markdown.blocks import (
    Block,
    Code,
    Heading,
    ListBlock,
    ListItem,
    Paragraph,
    Quote,
    Rule,
    Table,
)
from thoth.markdown.inline import PAD, InlineStyle, markup as _markup

__all__ = [
    "PAD",
    "Block",
    "Code",
    "Heading",
    "InlineStyle",
    "ListBlock",
    "ListItem",
    "Paragraph",
    "Quote",
    "Rule",
    "Table",
    "first_line",
    "next_step",
    "parse",
    "unchanged_prefix",
]

BULLETS = ("•", "◦", "▪")

_PARSER = (
    MarkdownIt("commonmark", {"html": False}).enable("table").enable("strikethrough")
)


# Why: over ruff's complexity limit of 10 today, until parse is split.
def parse(text: str, style: InlineStyle) -> list[Block]:  # noqa: C901
    tokens = _PARSER.parse(text)
    blocks: list[Block] = []
    lists: list[list[int]] = []
    items: list[ListItem] = []
    quoting = 0
    quote_parts: list[str] = []
    row: list[str] = []
    header: tuple[str, ...] = ()
    rows: list[tuple[str, ...]] = []
    in_head = False

    for index, token in enumerate(tokens):
        kind = token.type
        if kind == "heading_open":
            level = int(token.tag[1])
            blocks.append(Heading(level, _markup(tokens[index + 1], style)))
        elif kind in ("fence", "code_block"):
            language = token.info.strip().split(" ")[0] or None
            blocks.append(Code(language, token.content.rstrip("\n")))
        elif kind == "hr":
            blocks.append(Rule())
        elif kind == "blockquote_open":
            quoting += 1
        elif kind == "blockquote_close":
            quoting -= 1
            if quoting == 0:
                blocks.append(Quote("\n".join(quote_parts)))
                quote_parts = []
        elif kind in ("bullet_list_open", "ordered_list_open"):
            start = int(token.attrs.get("start", 1)) if token.attrs else 1
            lists.append([0 if kind == "bullet_list_open" else 1, start])
        elif kind in ("bullet_list_close", "ordered_list_close"):
            lists.pop()
            if not lists:
                blocks.append(ListBlock(tuple(items)))
                items = []
        elif kind == "list_item_open":
            depth = len(lists) - 1
            ordered, number = lists[-1]
            marker = f"{number}." if ordered else BULLETS[min(depth, 2)]
            if ordered:
                lists[-1][1] += 1
            items.append(ListItem(depth, marker, ""))
        elif kind == "thead_open":
            in_head = True
        elif kind == "thead_close":
            in_head = False
        elif kind == "tr_close":
            if in_head:
                header = tuple(row)
            else:
                rows.append(tuple(row))
            row = []
        elif kind in ("th_open", "td_open"):
            row.append(_markup(tokens[index + 1], style))
        elif kind == "table_close":
            blocks.append(Table(header, tuple(rows)))
            header, rows = (), []
        elif kind == "inline" and tokens[index - 1].type == "paragraph_open":
            markup = _markup(token, style)
            if lists and items and not items[-1].markup:
                items[-1] = ListItem(items[-1].depth, items[-1].marker, markup)
            elif quoting:
                quote_parts.append(markup)
            elif not lists:
                blocks.append(Paragraph(markup))
    return blocks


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

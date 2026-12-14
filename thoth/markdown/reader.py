"""Reads markdown-it's tokens into the blocks of an answer."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence

from markdown_it.token import Token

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
from thoth.markdown.embeds import embeds_of, pieces
from thoth.markdown.inline import InlineStyle, markup, run_markup
from thoth.markdown.open_list import OpenList

#: A Pango markup tag; the text between tags is escaped, so holds no '<'.
_TAG = re.compile(r"<[^>]*>")


class BlockReader:
    """markdown-it gives a flat run of tokens, and a list, a quote or a table
    spans many of them, so what is open is kept here from token to token."""

    def __init__(self, tokens: Sequence[Token], style: InlineStyle) -> None:
        self._tokens = tokens
        self._style = style
        self._index = 0
        self._blocks: list[Block] = []
        self._lists: list[OpenList] = []
        self._items: list[ListItem] = []
        self._quoting = 0
        self._quote_parts: list[str] = []
        self._row: list[str] = []
        self._header: tuple[str, ...] = ()
        self._rows: list[tuple[str, ...]] = []
        self._in_head = False
        #: Pictures and videos inside a list, a quote, a heading or a table,
        #: shown after the outermost.
        self._held: list[Embed] = []

    def read(self) -> list[Block]:
        for index, token in enumerate(self._tokens):
            self._index = index
            step = _STEPS.get(token.type)
            if step is not None:
                step(self)
        return self._blocks

    @property
    def _token(self) -> Token:
        return self._tokens[self._index]

    def _next_markup(self) -> str:
        """The markup of the inline token an opening token is followed by."""
        return markup(self._tokens[self._index + 1], self._style)

    def _heading(self) -> None:
        text = self._next_markup().rstrip()
        self._blocks.append(Heading(int(self._token.tag[1]), text))
        self._held.extend(embeds_of(self._next_children()))
        self._release_held()

    def _code(self) -> None:
        language = self._token.info.strip().split(" ")[0] or None
        self._blocks.append(Code(language, self._token.content.rstrip("\n")))

    def _rule(self) -> None:
        self._blocks.append(Rule())

    def _quote_opened(self) -> None:
        self._quoting += 1

    def _quote_closed(self) -> None:
        self._quoting -= 1
        if self._quoting == 0:
            self._blocks.append(Quote("\n".join(self._quote_parts)))
            self._quote_parts = []
            self._release_held()

    def _list_opened(self) -> None:
        token = self._token
        start = int(token.attrs.get("start", 1)) if token.attrs else 1
        self._lists.append(OpenList(token.type == "ordered_list_open", start))

    def _list_closed(self) -> None:
        self._lists.pop()
        if not self._lists:
            self._blocks.append(ListBlock(tuple(self._items)))
            self._items = []
            self._release_held()

    def _list_item(self) -> None:
        depth = len(self._lists) - 1
        self._items.append(ListItem(depth, self._lists[-1].next_marker(depth), ""))

    def _head_opened(self) -> None:
        self._in_head = True

    def _head_closed(self) -> None:
        self._in_head = False

    def _row_closed(self) -> None:
        if self._in_head:
            self._header = tuple(self._row)
        else:
            self._rows.append(tuple(self._row))
        self._row = []

    def _cell(self) -> None:
        self._row.append(self._next_markup().strip())
        self._held.extend(embeds_of(self._next_children()))

    def _table_closed(self) -> None:
        self._blocks.append(Table(self._header, tuple(self._rows)))
        self._header, self._rows = (), []
        self._release_held()

    def _paragraph(self) -> None:
        """A paragraph's text: a list item's first, a quote's next line, or a
        paragraph of its own outside lists."""
        if self._tokens[self._index - 1].type != "paragraph_open":
            return
        if not self._lists and not self._quoting:
            self._paragraph_pieces()
            return
        text = markup(self._token, self._style).rstrip()
        items = self._items
        if self._lists and items and not items[-1].markup:
            items[-1] = ListItem(items[-1].depth, items[-1].marker, text)
        elif self._quoting:
            self._quote_parts.append(text)
        self._held.extend(embeds_of(self._token.children or []))

    def _paragraph_pieces(self) -> None:
        for piece in pieces(self._token.children or []):
            if isinstance(piece, Embed):
                self._blocks.append(piece)
            elif _TAG.sub("", text := run_markup(piece, self._style)).strip():
                self._blocks.append(Paragraph(text.strip()))

    def _next_children(self) -> Sequence[Token]:
        return self._tokens[self._index + 1].children or []

    def _release_held(self) -> None:
        if not self._lists and not self._quoting:
            self._blocks.extend(self._held)
            self._held = []


_STEPS: dict[str, Callable[[BlockReader], None]] = {
    "heading_open": BlockReader._heading,
    "fence": BlockReader._code,
    "code_block": BlockReader._code,
    "hr": BlockReader._rule,
    "blockquote_open": BlockReader._quote_opened,
    "blockquote_close": BlockReader._quote_closed,
    "bullet_list_open": BlockReader._list_opened,
    "ordered_list_open": BlockReader._list_opened,
    "bullet_list_close": BlockReader._list_closed,
    "ordered_list_close": BlockReader._list_closed,
    "list_item_open": BlockReader._list_item,
    "thead_open": BlockReader._head_opened,
    "thead_close": BlockReader._head_closed,
    "tr_close": BlockReader._row_closed,
    "th_open": BlockReader._cell,
    "td_open": BlockReader._cell,
    "table_close": BlockReader._table_closed,
    "inline": BlockReader._paragraph,
}

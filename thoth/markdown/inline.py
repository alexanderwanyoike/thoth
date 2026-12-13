"""Inline text as Pango markup. Everything from the model is escaped first,
so markup or HTML in an answer is shown as text, never interpreted, and only
web and mail links become clickable."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from html import escape

from markdown_it.token import Token

from thoth.markdown.embeds import on_this_computer

LINK_SCHEMES = ("https://", "http://", "mailto:")
# Thin spaces stand in for padding, which Pango spans do not have.
PAD = chr(0x2009)
# Characters a URL may carry as they are; anything else is percent-encoded,
# so nothing in a link can close the attribute it sits in.
URL_SAFE = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    ":/?#[]@!$&'()*+,;=%-._~"
)


@dataclass(frozen=True)
class InlineStyle:
    """Colours Pango needs inline; everything else is the Skin's CSS."""

    code_foreground: str
    code_background: str


_TAGS = {
    "strong_open": "<b>",
    "em_open": "<i>",
    "s_open": "<s>",
    "strong_close": "</b>",
    "em_close": "</i>",
    "s_close": "</s>",
}


def _quote(url: str) -> str:
    return "".join(
        chr(byte) if chr(byte) in URL_SAFE else f"%{byte:02X}" for byte in url.encode()
    )


#: CommonMark: a line break in the source is a space, the drawer rewrapping the
#: paragraph to its own width; only an explicit break starts a new line.
_BREAKS = {"softbreak": " ", "hardbreak": "\n"}


def _inline(tokens: Sequence[Token], style: InlineStyle) -> str:
    out: list[str] = []
    linking: list[bool] = []
    for token in tokens:
        if token.type in ("text", "html_inline"):
            out.append(escape(token.content, quote=False))
        elif token.type in _BREAKS:
            out.append(_BREAKS[token.type])
        elif token.type == "code_inline":
            out.append(
                f'<span font_family="monospace" '
                f'foreground="{style.code_foreground}" '
                f'background="{style.code_background}">'
                f"{PAD}{escape(token.content, quote=False)}{PAD}</span>"
            )
        elif token.type in _TAGS:
            out.append(_TAGS[token.type])
        elif token.type == "link_open":
            href = str(token.attrs.get("href", ""))
            allowed = href.startswith(LINK_SCHEMES)
            linking.append(allowed)
            if allowed:
                out.append(f'<a href="{escape(_quote(href))}">')
        elif token.type == "link_close" and linking.pop():
            out.append("</a>")
        elif token.type == "image":
            out.append(_image(token, in_web_link=any(linking)))
    return "".join(out)


def _image(token: Token, *, in_web_link: bool) -> str:
    """A picture on this computer is a block of its own, leaving its words
    only to a web link it is the text of; any other picture is its words,
    linked when it is on the web."""
    source = str(token.attrs["src"])
    words = escape(token.content, quote=False)
    if on_this_computer(source):
        return words if in_web_link else ""
    if source.startswith(LINK_SCHEMES):
        return f'<a href="{escape(_quote(source))}">{words}</a>'
    return words


def markup(token: Token, style: InlineStyle) -> str:
    """An inline token's text as Pango markup."""
    return run_markup(token.children or [], style)


def run_markup(tokens: Sequence[Token], style: InlineStyle) -> str:
    """A run of an inline token's children as Pango markup."""
    return _inline(tokens, style)

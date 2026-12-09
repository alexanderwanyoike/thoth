from typing import Literal

from thoth.engine import Tokens
from thoth.way_in.typed_form import TypedForm


class TokensForm(TypedForm[Literal["tokens"]]):
    input: int
    output: int
    reasoning: int
    cache_read: int
    cache_write: int


def encode_tokens(tokens: Tokens) -> TokensForm:
    return {
        "type": "tokens",
        "input": tokens.input,
        "output": tokens.output,
        "reasoning": tokens.reasoning,
        "cache_read": tokens.cache_read,
        "cache_write": tokens.cache_write,
    }


def decode_tokens(form: TokensForm) -> Tokens:
    return Tokens(
        form["input"],
        form["output"],
        form["reasoning"],
        form["cache_read"],
        form["cache_write"],
    )

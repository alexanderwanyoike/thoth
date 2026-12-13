"""The text and highlights for a passage of a rendered answer."""

from collections.abc import Callable
from enum import StrEnum

type Position = tuple[int, int]


class Break(StrEnum):
    BLOCK = "\n\n"
    ROW = "\n"
    COLUMN = "\t"
    AFTER_MARKER = " "


def passage(
    anchor: Position, cursor: Position, read: Callable[[int], tuple[str, Break]]
) -> tuple[str, dict[int, tuple[int, int]]]:
    first, last = sorted((anchor, cursor))
    pieces: list[str] = []
    ranges = {}
    for index in range(first[0], last[0] + 1):
        text, separator = read(index)
        start = first[1] if index == first[0] else 0
        end = last[1] if index == last[0] else len(text)
        ranges[index] = start, end
        if index != first[0]:
            pieces.append(separator)
        pieces.append(text[start:end])
    return "".join(pieces), ranges

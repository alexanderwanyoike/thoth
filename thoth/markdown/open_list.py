"""A list the reader is inside."""

from __future__ import annotations

from dataclasses import dataclass

BULLETS = ("•", "◦", "▪")


@dataclass
class OpenList:
    ordered: bool
    number: int

    def next_marker(self, depth: int) -> str:
        """The marker of its next item at ``depth``, which takes its number."""
        if not self.ordered:
            return BULLETS[min(depth, 2)]
        marker = f"{self.number}."
        self.number += 1
        return marker

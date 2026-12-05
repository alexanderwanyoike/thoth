"""A message sent while an answer runs, waiting its turn."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Waiting:
    """A message sent while Thoth worked, not yet taken in."""

    message: str
    text: str

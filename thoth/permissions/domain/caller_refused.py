"""The verdict on an admin password request from a caller that is not who it must be."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CallerRefused:
    """No card and no dialog: the caller is not who it must be."""

    reason: str

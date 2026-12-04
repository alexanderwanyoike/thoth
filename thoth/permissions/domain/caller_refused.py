"""The verdict on an admin password request from a caller that fails its checks."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CallerRefused:
    """No card and no dialog: the caller failed its checks."""

    reason: str

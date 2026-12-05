"""What the helper hears back when it asks the Harness."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HarnessAnswer:
    """What came back when the helper asked the Harness: the password if the
    person allowed it, or the D-Bus error if the call failed."""

    password: str | None = None
    error: str | None = None

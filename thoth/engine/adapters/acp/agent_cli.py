"""What makes the ACP Engine one Agent CLI rather than another."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentCli:
    name: str
    #: The argv that starts it speaking ACP over its stdin and stdout.
    command: tuple[str, ...]

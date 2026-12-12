"""What makes the ACP Engine one Agent CLI rather than another."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from thoth.engine import Action


@dataclass(frozen=True)
class AgentCli:
    name: str
    #: The argv that starts it speaking ACP over its stdin and stdout.
    command: tuple[str, ...]
    #: Its own tool names, as Osiris names their actions.
    names: Mapping[str, Action] = field(default_factory=dict)
    #: The ``_meta`` key of a usage update that carries a plan limit; "" for
    #: an agent CLI that reports none.
    plan_limits: str = ""

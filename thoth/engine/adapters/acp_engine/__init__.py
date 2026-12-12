"""The ACP Engine: one adapter, built by data, that drives an Agent CLI
(Claude Code through its ACP adapter, or Antigravity) over the Agent Client
Protocol (Thoth ADR 0008)."""

from thoth.engine.adapters.acp_engine.agent_cli import AgentCli
from thoth.engine.adapters.acp_engine.engine import AcpEngine, connect

__all__ = ["AcpEngine", "AgentCli", "connect"]

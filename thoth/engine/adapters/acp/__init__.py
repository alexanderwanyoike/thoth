"""The ACP Engine: one adapter, built by data, that drives an Agent CLI
(Claude Code through its ACP adapter, or Antigravity) over the Agent Client
Protocol (Thoth ADR 0008)."""

from thoth.engine.adapters.acp.acp_engine import AcpEngine, connect
from thoth.engine.adapters.acp.agent_cli import AgentCli

__all__ = ["AcpEngine", "AgentCli", "connect"]

"""The opencode Engine (Osiris ADR 0015), over opencode's HTTP service."""

from thoth.engine.adapters.opencode.engine import OpencodeEngine
from thoth.engine.adapters.opencode.service import Service, locate

__all__ = ["OpencodeEngine", "Service", "locate"]

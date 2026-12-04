"""The opencode Engine (Osiris ADR 0015), over opencode's HTTP service."""

from thoth.engine.adapters.opencode.engine import OpencodeEngine
from thoth.engine.adapters.opencode.service import SERVICE_FILE, Service, locate

__all__ = ["SERVICE_FILE", "OpencodeEngine", "Service", "locate"]
